"""Agreement within a panel of judges on the same answers (item 5 and its extension; D17).

Reads decisions.jsonl files written by bench/rescore.py, any number per rater. In every row `original_met` is the
decision of the judge of record and `met` the decision of the rater named in `judge`, on the same (answer, criterion).
Decisions are keyed by (log file, sample id, epoch, criterion id). p1 is scored by the harness, not by a judge, and is
left out; so are the rollouts listed in --unanswered (two judges agree trivially on an empty answer). A rater that is
also an agent never counts on its own answers: those decisions are dropped for that rater (the model names are compared
after the provider prefix and the -ctxNNk suffix are removed) and reported as a count.

Reports, with cluster-bootstrap 95% intervals over reviews (bench/agreement.py functions, resamples and seed):
  every pair of raters, the judge of record included, on the decisions both made: n, agreement, Cohen's kappa, Gwet's AC1;
  Fleiss' kappa and the unanimous share over all raters, on the decisions every rater made, overall and per family;
  each agent's mean score on the judged criteria under each rater, on the answers every eligible rater judged.
CPU only; nothing here calls a model and nothing changes a score of record.

Usage (repo root, the pt environment like bench/agreement.py):
  python bench/judge_panel.py \
      --decisions logs/judge2-sample-laguna/decisions.jsonl logs/judge2-sample-ripple/decisions.jsonl \
      --unanswered logs/judge2-cleanroom-src/unanswered.json --out results/judge_panel_sample
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.agreement import N_BOOT, SEED, bootstrap, metrics  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
STATS = ("agreement", "kappa", "ac1")


def base(model: str | None) -> str:
    """ollama/gemma4:31b-mlx-ctx64k -> gemma4:31b-mlx."""
    return re.sub(r"-ctx\d+k$", "", (model or "").split("/", 1)[-1])


def load(paths: list[str], unanswered: set) -> tuple[str, dict, dict, dict]:
    """(record judge, decisions per rater name, answer model per key, family and points per key)."""
    raters: dict[str, dict] = defaultdict(dict)
    record_judges, model_of, meta = set(), {}, {}
    for p in paths:
        for line in Path(p).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r["criterion_id"] == "p1" or (r["log"], r["sample_id"], int(r["epoch"])) in unanswered:
                continue
            key = (r["log"], r["sample_id"], int(r["epoch"]), r["criterion_id"])
            model_of[key] = base(r["model"])
            meta[key] = {"family": r.get("family"), "points": r.get("points")}
            for name, val in ((base(r.get("original_judge")), r.get("original_met")), (base(r["judge"]), r.get("met"))):
                if val is None or not name:
                    continue
                if key in raters[name] and raters[name][key] != bool(val):
                    sys.exit(f"two different decisions of {name} for {key}")
                raters[name][key] = bool(val)
            if r.get("original_judge"):
                record_judges.add(base(r["original_judge"]))
    if len(record_judges) != 1:
        sys.exit(f"expected one judge of record, found {sorted(record_judges)}")
    return record_judges.pop(), dict(raters), model_of, meta


def fleiss(rows: list[list[bool]]) -> float:
    """Fleiss' kappa for binary decisions: one list of the raters' decisions per (answer, criterion)."""
    if not rows or len(rows[0]) < 2:
        return math.nan
    m, n = len(rows[0]), len(rows)
    met = [sum(r) for r in rows]
    p_bar = sum((k * (k - 1) + (m - k) * (m - k - 1)) / (m * (m - 1)) for k in met) / n
    p = sum(met) / (n * m)
    p_e = p * p + (1 - p) * (1 - p)
    return (p_bar - p_e) / (1 - p_e) if p_e < 1 - 1e-12 else math.nan


def fleiss_block(rows_by_cluster: dict[str, list[list[bool]]], n_boot: int = N_BOOT, seed: int = SEED) -> dict:
    rows = [r for rs in rows_by_cluster.values() for r in rs]
    out = {"n": len(rows), "raters": len(rows[0]) if rows else 0, "fleiss_kappa": fleiss(rows),
           "unanimous": (sum(1 for r in rows if len(set(r)) == 1) / len(rows)) if rows else math.nan}
    keys = sorted(rows_by_cluster)
    if len(keys) > 1:
        rng = np.random.default_rng(seed)
        draws = []
        for _ in range(n_boot):
            pick = rng.integers(0, len(keys), len(keys))
            v = fleiss([r for i in pick for r in rows_by_cluster[keys[i]]])
            if not math.isnan(v):
                draws.append(v)
        out["ci"] = {"lo": float(np.percentile(draws, 2.5)), "hi": float(np.percentile(draws, 97.5))} if draws else {}
    return out


def judged_score(keys: list[tuple], dec: dict, meta: dict) -> float:
    """clip((positive points met - penalty points met) / positive points) over the judged criteria of one answer."""
    total = sum(meta[k]["points"] for k in keys if meta[k]["points"] > 0)
    got = sum(meta[k]["points"] for k in keys if dec[k])
    return min(1.0, max(0.0, got / total)) if total else math.nan


def fmt(x: float | None, ci: dict | None = None) -> str:
    if x is None or x != x:
        return "n/a"
    s = f"{0.0 if abs(x) < 5e-4 else x:.3f}"
    return s + (f" [{ci['lo']:.3f}, {ci['hi']:.3f}]" if ci and ci.get("lo") == ci.get("lo") else "")


def main() -> None:
    ap = argparse.ArgumentParser(description="Agreement within a panel of judges (decisions.jsonl files from bench/rescore.py).")
    ap.add_argument("--decisions", nargs="+", required=True)
    ap.add_argument("--unanswered", default=None, help="JSON list of [log file name, sample id, epoch] to drop")
    ap.add_argument("--out", required=True, help="path prefix; writes <prefix>.md and <prefix>.json")
    a = ap.parse_args()
    unanswered = {(x[0], x[1], int(x[2])) for x in json.loads(Path(a.unanswered).read_text())} if a.unanswered else set()
    record, raters, model_of, meta = load(a.decisions, unanswered)
    own = {name: sum(1 for k in dec if model_of[k] == name) for name, dec in raters.items()}
    raters = {name: {k: v for k, v in dec.items() if model_of[k] != name} for name, dec in raters.items()}
    names = [record] + sorted(n for n in raters if n != record)
    data = json.loads((ROOT / "data" / "items.json").read_text(encoding="utf-8"))
    items = data if isinstance(data, list) else data["items"]
    review_of = {it["id"]: str(it["review"].get("pmid") or it["review"].get("doi")) for it in items}

    res: dict = {"judge_of_record": record, "raters": names, "files": a.decisions, "unanswered_dropped": len(unanswered),
                 "own_answer_decisions_dropped": {n: c for n, c in own.items() if c}, "per_rater": {}, "pairs": {}}
    for n in names:
        dec = raters[n]
        res["per_rater"][n] = {"decisions": len(dec), "met_rate": (sum(dec.values()) / len(dec)) if dec else math.nan,
                               "role": "judge of record" if n == record else "rater"}
    for r1, r2 in itertools.combinations(names, 2):
        common = sorted(set(raters[r1]) & set(raters[r2]))
        clusters: dict[str, list] = defaultdict(list)
        for k in common:
            clusters[review_of.get(k[1], k[1])].append((raters[r1][k], raters[r2][k]))
        m = metrics([p for ps in clusters.values() for p in ps])
        if m["n"]:
            m["ci"] = bootstrap(clusters) if len(clusters) > 1 else {}
            m["clusters"] = len(clusters)
        res["pairs"][f"{r1} | {r2}"] = m

    complete = sorted(set.intersection(*(set(raters[n]) for n in names)))
    by_cluster: dict[str, list] = defaultdict(list)
    by_family: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for k in complete:
        row = [raters[n][k] for n in names]
        by_cluster[review_of.get(k[1], k[1])].append(row)
        by_family[meta[k]["family"]][review_of.get(k[1], k[1])].append(row)
    res["panel"] = fleiss_block(by_cluster)
    res["panel_by_family"] = {f: fleiss_block(c) for f, c in sorted(by_family.items())}

    answers: dict[tuple, list] = defaultdict(list)
    for k in set().union(*(set(raters[n]) for n in names)):
        answers[k[:3]].append(k)
    res["by_agent"] = {}
    for agent in sorted({model_of[ks[0]] for ks in answers.values()}):
        eligible = [n for n in names if n != agent]
        keep = [ks for ans, ks in answers.items() if model_of[ks[0]] == agent and all(k in raters[n] for n in eligible for k in ks)]
        row = {"answers": len(keep), "own": [n for n in names if n == agent]}
        for n in eligible:
            row[n] = float(np.mean([judged_score(ks, raters[n], meta) for ks in keep])) if keep else math.nan
        res["by_agent"][agent] = row

    L = [f"# Agreement within a panel of judges ({len(names)} raters)", "",
         f"Judge of record: {record}. Raters: {', '.join(names[1:])}. p1 is scored by the harness and left out. "
         f"Intervals: 95%, cluster bootstrap over reviews ({N_BOOT} resamples, seed {SEED}).", ""]
    if unanswered:
        L += [f"Rollouts with no submitted answer dropped: those listed in {a.unanswered} ({len(unanswered)}).", ""]
    if res["own_answer_decisions_dropped"]:
        L += ["A rater that is also an agent is not counted on its own answers: "
              + "; ".join(f"{n}, {c} decisions" for n, c in res["own_answer_decisions_dropped"].items()) + ".", ""]
    L += ["## Raters", "", "| Rater | Role | Decisions | Met rate |", "|---|---|---:|---:|"]
    for n in names:
        p = res["per_rater"][n]
        L.append(f"| {n} | {p['role']} | {p['decisions']} | {fmt(p['met_rate'])} |")
    L += ["", "## Every pair of raters (on the decisions both made)", "",
          "| Pair | n | Agreement | Cohen's kappa | Gwet's AC1 | Met: first | Met: second |", "|---|---:|---|---|---|---:|---:|"]
    for pair, m in res["pairs"].items():
        if m["n"]:
            ci = m.get("ci", {})
            L.append(f"| {pair} | {m['n']} | " + " | ".join(fmt(m[s], ci.get(s)) for s in STATS)
                     + f" | {fmt(m['met_rate_physician'])} | {fmt(m['met_rate_judge'])} |")
    pn = res["panel"]
    L += ["", "## All raters together (on the decisions every rater made)", "",
          f"Decisions: {pn['n']}; Fleiss' kappa {fmt(pn['fleiss_kappa'], pn.get('ci'))}; unanimous {fmt(pn['unanimous'])}.", "",
          "| Family | n | Fleiss' kappa | Unanimous |", "|---|---:|---|---:|"]
    for f, b in res["panel_by_family"].items():
        L.append(f"| {f} | {b['n']} | {fmt(b['fleiss_kappa'], b.get('ci'))} | {fmt(b['unanimous'])} |")
    L += ["", "## Mean score on the judged criteria, by agent and rater", "",
          "On the answers every eligible rater judged; \"own\" marks a rater that is the agent itself (not counted).", "",
          "| Agent | Answers | " + " | ".join(names) + " |", "|---|---:|" + "---:|" * len(names)]
    for agent, row in res["by_agent"].items():
        L.append(f"| {agent} | {row['answers']} | " + " | ".join("own" if n in row["own"] else fmt(row.get(n)) for n in names) + " |")
    out = Path(a.out)
    out.with_suffix(".md").write_text("\n".join(L) + "\n", encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print("\n".join(L[:4]))
    print(f"wrote {out.with_suffix('.md')} and {out.with_suffix('.json')}")


if __name__ == "__main__":
    main()
