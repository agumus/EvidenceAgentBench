"""Agent means and rankings under the judge of record and a second judge, recomputed from decisions (item 5).

Reads decisions.jsonl files of bench/rescore.py: every active criterion of every rollout, p1 included, with the second
judge's `met` and the judge of record's `original_met` (p1 is scored by the harness and is the same for both). Each
rollout's rubric score is recomputed under each judge with the scorer's arithmetic (bench/evidence_bench.rubric_points:
positive points met minus penalty points met, floored at 0, over the positive points; an undecided criterion counts as
not met). --exclude-criteria leaves criteria out of the arithmetic for a sensitivity analysis. Per agent: the mean over
items (rollouts of an item averaged first) with a 95% cluster-bootstrap CI over reviews, and the paired comparisons with
the project's ranking rule, all through bench/summarize.py's own functions (boot_ci, item_means, paired), so that the
numbers match the main results tables. --check gives the summary JSON of the source logs (bench/summarize.py): without
exclusions the recomputed means of the judge of record must reproduce it, which checks the recomputation itself.
CPU only (eab environment).

Usage (repo root):
  python bench/judge_rankings.py --decisions logs/judge2-cleanroom-laguna/decisions.jsonl --check results/matrix-cleanroom.json \
      --out results/judge_rankings_cleanroom
  python bench/judge_rankings.py --decisions ... --exclude-criteria p2 --out results/judge_rankings_cleanroom_no_p2
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.summarize import boot_ci, item_clusters, item_means, paired  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
N_BOOT, SEED, MDD = 1000, 7, 0.07


def rollout_scores(rows: list[dict], key: str, exclude: set[str], review_of: dict[str, str]) -> list[dict]:
    by: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        by[(r["log"], r["model"], r["sample_id"], int(r["epoch"]))].append(r)
    out = []
    for (log, model, sid, ep), rs in sorted(by.items()):
        rs = [r for r in rs if r["criterion_id"] not in exclude]
        total = sum(r["points"] for r in rs if r["points"] > 0)
        achieved = sum(r["points"] for r in rs if r["points"] > 0 and r[key] is True)
        penalty = sum(-r["points"] for r in rs if r["points"] < 0 and r[key] is True)
        out.append({"log": log, "model": model, "sample_id": sid, "epoch": ep, "review_pmid": review_of.get(sid, ""),
                    "rubric_score": max(0.0, achieved - penalty) / total if total > 0 else 0.0})
    return out


def summarise(rows: list[dict]) -> dict:
    by_model: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_model[r["model"]].append(r)
    agents = {}
    for m, rs in sorted(by_model.items()):
        means = item_means(rs)
        cl = item_clusters(rs)
        vals = np.array(list(means.values()), dtype=float)
        agents[m] = {"n_rollouts": len(rs), "n_items": len(means), "mean_score": float(vals.mean()),
                     "ci95": boot_ci(vals, N_BOOT, SEED, [cl[i] for i in means])}
    return {"agents": agents, "paired": paired(dict(by_model), N_BOOT, SEED, MDD)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--decisions", nargs="+", required=True)
    ap.add_argument("--exclude-criteria", nargs="*", default=[])
    ap.add_argument("--check", default=None, help="summary JSON of the source logs (bench/summarize.py) to reproduce")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = [json.loads(l) for p in a.decisions for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]
    judges = sorted({r["judge"] for r in rows}); records = sorted({r["original_judge"] for r in rows})
    if len(judges) != 1 or len(records) != 1:
        sys.exit(f"expected one second judge and one judge of record, found {judges} and {records}")
    data = json.loads((ROOT / "data" / "items.json").read_text(encoding="utf-8"))
    items = data if isinstance(data, list) else data["items"]
    review_of = {it["id"]: str(it["review"].get("pmid") or "") for it in items}
    exclude = set(a.exclude_criteria)
    res = {"judge_of_record": records[0], "second_judge": judges[0], "files": a.decisions, "excluded_criteria": sorted(exclude),
           "mdd": MDD, "n_boot": N_BOOT, "seed": SEED,
           "judge_of_record_scores": summarise(rollout_scores(rows, "original_met", exclude, review_of)),
           "second_judge_scores": summarise(rollout_scores(rows, "met", exclude, review_of))}
    if a.check:
        ref = json.loads(Path(a.check).read_text(encoding="utf-8"))["summaries"]
        got = res["judge_of_record_scores"]["agents"]
        worst = max(abs(got[m]["mean_score"] - ref[m]["mean_score"]) for m in got)
        res["check"] = {"against": a.check, "max_abs_difference": worst, "exclusions": sorted(exclude)}
        if not exclude and worst > 1e-9:
            sys.exit(f"recomputed means of the judge of record differ from {a.check} by {worst}")
    ranked = lambda s: sorted((p["a"].split("/")[-1], p["b"].split("/")[-1]) for p in s["paired"] if str(p.get("ranked", "")).startswith("yes"))
    res["ranked_pairs"] = {"judge_of_record": ranked(res["judge_of_record_scores"]), "second_judge": ranked(res["second_judge_scores"])}
    short = lambda m: m.split("/")[-1].replace("-ctx64k", "").replace("-ctx128k", "")
    L = [f"# Agent means and rankings: {short(records[0])} (judge of record) and {short(judges[0])} (second judge)", "",
         "Recomputed from the criterion decisions with the scorer's arithmetic; means over items with a 95% cluster-bootstrap CI over "
         f"reviews ({N_BOOT} resamples, seed {SEED}); pairs ranked only if the paired difference is at least {MDD} and its CI excludes 0."]
    if exclude:
        L += ["", f"**Sensitivity analysis: criteria left out of the scores: {', '.join(sorted(exclude))}.**"]
    if a.check:
        L += ["", f"Check: the judge of record's recomputed means differ from `{a.check}` by at most {res['check']['max_abs_difference']:.2g}"
              + (" (exact reproduction required without exclusions)." if not exclude else " (exclusions change the scores).")]
    L += ["", "| Agent | Rollouts | Judge of record | Second judge | Difference |", "|---|---:|---|---|---:|"]
    R, S = res["judge_of_record_scores"]["agents"], res["second_judge_scores"]["agents"]
    for m in R:
        L.append(f"| {short(m)} | {R[m]['n_rollouts']} | {R[m]['mean_score']:.3f} [{R[m]['ci95'][0]:.3f}, {R[m]['ci95'][1]:.3f}] | "
                 f"{S[m]['mean_score']:.3f} [{S[m]['ci95'][0]:.3f}, {S[m]['ci95'][1]:.3f}] | {S[m]['mean_score'] - R[m]['mean_score']:+.3f} |")
    L += ["", "| Pair (a minus b) | Judge of record | Ranked | Second judge | Ranked |", "|---|---|---|---|---|"]
    for p, q in zip(res["judge_of_record_scores"]["paired"], res["second_judge_scores"]["paired"]):
        L.append(f"| {short(p['a'])} minus {short(p['b'])} | {p['mean_diff']:+.3f} [{p['ci95'][0]:+.3f}, {p['ci95'][1]:+.3f}] | {p['ranked']} | "
                 f"{q['mean_diff']:+.3f} [{q['ci95'][0]:+.3f}, {q['ci95'][1]:+.3f}] | {q['ranked']} |")
    out = Path(a.out)
    out.with_suffix(".md").write_text("\n".join(L) + "\n", encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print("\n".join(L[-(len(R) + len(res['judge_of_record_scores']['paired']) + 5):]))
    print(f"wrote {out.with_suffix('.md')} and {out.with_suffix('.json')}")


if __name__ == "__main__":
    main()
