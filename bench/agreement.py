"""Judge-physician agreement on the blind grading sample (task T4.3a; RUNPLAN item 1, A4; D7: a single-rater pilot).

Inputs:
  --grades           the physician's returned grading workbook, read by key (answer code in column A, criterion id in column
                     B, on any sheet; formatting and drop-downs ignored, so any spreadsheet program's .xlsx reads the same);
  --record           the private record of bench/build_grading_pack.py: which criteria, with which wording, were in the pack;
  --key              logs/private/physician_sample_physician_sheet_key.csv (answer code to model, item, epoch and review);
  judge decisions, one of:
    --judge-decisions  decisions.jsonl from bench/rescore.py on the sampled answers with the rubrics of the pack (the
                       analysis: same wording for both raters), or
    --judge-from-key   the draft-0 decisions stored in the key (dry runs; a criterion whose wording differs from the pack's
                       is left out and listed).
Outputs in --out-dir (private: it names models): agreement.md, agreement.json, disagreements.csv.

Statistics, overall, per criterion family and per criterion, the physician as the reference:
  percent agreement; Cohen's kappa; Gwet's AC1 (stable when one category dominates, as "met" does here and "not present"
  does for the penalties); macro-F1 over the two classes; the 2x2 table; each rater's rate of "met". 95% intervals: cluster
  bootstrap over reviews (each sampled question is its own review here), 1,000 resamples, seed 7, percentiles; resamples
  where a statistic is undefined (kappa when both raters use one category) are dropped and counted.
Answer level: each answer's rubric score from the physician's grades and from the judge's (p1 from the harness for both):
mean difference with its interval and Spearman's rho. Per agent: agreement on that agent's answers.

Usage (repo root, an environment with openpyxl and numpy, e.g. pt):
  python bench/agreement.py --grades <returned.xlsx> --record logs/private/Blind_Grading_record.json \
      --key logs/private/physician_sample_physician_sheet_key.csv --judge-decisions logs/physician-sample-v1/decisions.jsonl \
      --out-dir ../physicians/later_blind-grading/returned/agreement
CPU only: nothing here calls a model.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import openpyxl

ROOT = Path(__file__).resolve().parents[1]
TR = timezone(timedelta(hours=3))
YES = {"y", "yes", "e", "evet", "true", "1", "met"}
NO = {"n", "no", "h", "hayir", "hayır", "false", "0", "not met"}
CRITERION_RE = re.compile(r"[cp]\d")
RESP_RE = re.compile(r"R\d{2,3}")
N_BOOT, SEED = 1000, 7
FAMILY_ORDER = ["conclusion", "certainty", "citations", "harms", "item-specific", "penalty"]


def sha256_text(t: str) -> str:
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


def sha256_file(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def norm(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


# ----------------------------------------------------------------------------------------------------------------------
# Statistics
# ----------------------------------------------------------------------------------------------------------------------
def metrics(pairs: list[tuple[bool, bool]]) -> dict:
    """pairs: (physician met, judge met). The physician is the reference for F1."""
    n = len(pairs)
    if n == 0:
        return {"n": 0}
    a = sum(1 for p, j in pairs if p and j)
    b = sum(1 for p, j in pairs if not p and j)
    c = sum(1 for p, j in pairs if p and not j)
    d = n - a - b - c
    po = (a + d) / n
    pj, pp = (a + b) / n, (a + c) / n
    pe = pj * pp + (1 - pj) * (1 - pp)
    kappa = (po - pe) / (1 - pe) if pe < 1 - 1e-12 else math.nan
    pi = (pj + pp) / 2
    pe_g = 2 * pi * (1 - pi)
    ac1 = (po - pe_g) / (1 - pe_g)
    f_pos = 2 * a / (2 * a + b + c) if (2 * a + b + c) else math.nan
    f_neg = 2 * d / (2 * d + b + c) if (2 * d + b + c) else math.nan
    defined = [f for f in (f_pos, f_neg) if not math.isnan(f)]
    return {"n": n, "agreement": po, "kappa": kappa, "ac1": ac1, "macro_f1": sum(defined) / len(defined) if defined else math.nan,
            "f1_met": f_pos, "f1_not_met": f_neg, "met_rate_physician": pp, "met_rate_judge": pj,
            "table": {"both_met": a, "judge_only_met": b, "physician_only_met": c, "neither_met": d}}


STATS = ("agreement", "kappa", "ac1", "macro_f1")


def bootstrap(clusters: dict[str, list[tuple[bool, bool]]], n_boot: int = N_BOOT, seed: int = SEED) -> dict:
    """Percentile intervals from resampling clusters with replacement."""
    keys = sorted(clusters)
    rng = np.random.default_rng(seed)
    draws = {s: [] for s in STATS}
    for _ in range(n_boot):
        pick = rng.integers(0, len(keys), len(keys))
        pairs = [p for i in pick for p in clusters[keys[i]]]
        m = metrics(pairs)
        for s in STATS:
            draws[s].append(m.get(s, math.nan))
    out = {}
    for s in STATS:
        v = np.array([x for x in draws[s] if not math.isnan(x)])
        out[s] = {"lo": float(np.percentile(v, 2.5)) if len(v) else math.nan,
                  "hi": float(np.percentile(v, 97.5)) if len(v) else math.nan, "undefined_resamples": int(n_boot - len(v))}
    return out


def rank(x: list[float]) -> np.ndarray:
    a = np.asarray(x, dtype=float)
    order = a.argsort(kind="mergesort")
    r = np.empty(len(a))
    r[order] = np.arange(1, len(a) + 1)
    for v in np.unique(a):                         # average ranks for ties
        idx = np.where(a == v)[0]
        if len(idx) > 1:
            r[idx] = r[idx].mean()
    return r


def spearman(x: list[float], y: list[float]) -> float:
    if len(x) < 3:
        return math.nan
    rx, ry = rank(x), rank(y)
    if rx.std() == 0 or ry.std() == 0:
        return math.nan
    return float(np.corrcoef(rx, ry)[0, 1])


def rubric_score(criteria: list[dict], met: dict[str, bool]) -> float:
    """Part 3.4 arithmetic, as in bench/evidence_bench.py rubric_points."""
    pos = [c for c in criteria if c["points"] > 0]
    total = sum(c["points"] for c in pos)
    achieved = sum(c["points"] for c in pos if met.get(c["id"]) is True)
    penalties = sum(-c["points"] for c in criteria if c["points"] < 0 and met.get(c["id"]) is True)
    return max(0.0, achieved - penalties) / total if total else 0.0


# ----------------------------------------------------------------------------------------------------------------------
# Inputs
# ----------------------------------------------------------------------------------------------------------------------
def read_grades(path: Path) -> tuple[dict, list[dict]]:
    """(answer code, criterion id) to the physician's value; problems: invalid values, repeated keys."""
    wb = openpyxl.load_workbook(path, data_only=True)
    grades, problems = {}, []
    for ws in wb.worksheets:
        for r, row in enumerate(ws.iter_rows(min_row=1, max_row=min(ws.max_row, 20000), max_col=7, values_only=True), start=1):
            row = list(row) + [None] * (7 - len(row))
            a, b = norm(row[0]), norm(row[1])
            if not (RESP_RE.fullmatch(a) and CRITERION_RE.fullmatch(b)):
                continue
            raw, note = norm(row[5]), norm(row[6])
            low = raw.lower().rstrip(".")
            value = True if low in YES else (False if low in NO else None)
            key = (a, b)
            if key in grades:
                problems.append({"kind": "repeated_row", "key": f"{a}/{b}", "detail": f"{ws.title} row {r}"})
                continue
            if raw and value is None:
                problems.append({"kind": "invalid_value", "key": f"{a}/{b}", "detail": f"'{raw}' ({ws.title} row {r})"})
            grades[key] = {"met": value, "raw": raw, "note": note, "sheet": ws.title, "row": r}
    return grades, problems


def read_key(path: Path) -> tuple[dict, dict]:
    """Answer code to model, item, epoch, review; and (answer code, criterion) to the stored judge decision (draft-0)."""
    responses, decisions = {}, {}
    with Path(path).open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            responses.setdefault(r["resp_key"], {"model": r["model"], "item_id": r["item_id"], "epoch": int(r["epoch"]),
                                                 "review": r.get("review_pmid") or r["item_id"]})
            decisions[(r["resp_key"], r["criterion_id"])] = {
                "met": {"Y": True, "N": False}.get(r["judge_met"]), "graded_by": r["graded_by"], "points": int(float(r["points"])),
                "explanation": r.get("judge_explanation") or "", "family": r.get("family")}
    return responses, decisions


def judge_from_jsonl(path: Path, responses: dict) -> dict:
    """decisions.jsonl of bench/rescore.py to (answer code, criterion) -> decision with the criterion wording."""
    by_triple = {(v["model"], v["item_id"], v["epoch"]): k for k, v in responses.items()}
    out = {}
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            rk = by_triple.get((d["model"], str(d["sample_id"]), int(d["epoch"])))
            if rk is None:
                continue
            out[(rk, d["criterion_id"])] = {"met": d.get("met"), "criterion": d.get("criterion") or "", "points": d.get("points"),
                                            "explanation": d.get("explanation") or "", "family": d.get("family"),
                                            "graded_by": "harness" if d["criterion_id"] == "p1" else "judge",
                                            "rubric_version": d.get("rubric_version")}
    return out


def sheet_texts(manifest_path: Path) -> dict:
    """(answer code, criterion) to the wording the judge used in the draw (the blind sheet of the frozen sample)."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    path = ROOT / manifest["private_files"]["sheet"]["path"]
    if sha256_file(path) != manifest["private_files"]["sheet"]["sha256"]:
        sys.exit(f"{path} does not match the frozen sample")
    with path.open(newline="", encoding="utf-8") as f:
        return {(r["resp_key"], r["criterion_id"]): r["criterion"] for r in csv.DictReader(f)}


# ----------------------------------------------------------------------------------------------------------------------
# Analysis
# ----------------------------------------------------------------------------------------------------------------------
def analyse(grades: dict, record: dict, responses: dict, judge: dict, harness_p1: dict) -> dict:
    rows, skipped = [], Counter()
    skipped_list = []
    for rk, rr in sorted(record["responses"].items()):
        for c in rr["criteria"]:
            key = (rk, c["id"])
            g, j = grades.get(key), judge.get(key)
            why = None
            if g is None:
                why = "row missing in the returned workbook"
            elif g["met"] is None:
                why = "no valid grade (empty or not Y/N)"
            elif j is None:
                why = "no judge decision"
            elif j["met"] is None:
                why = "judge output unparseable"
            elif j.get("criterion") is not None and sha256_text(j["criterion"]) != c["criterion_sha256"]:
                why = "wording differs between the pack and the judge's run"
            if why:
                skipped[why] += 1
                skipped_list.append({"resp_key": rk, "criterion_id": c["id"], "reason": why})
                continue
            rows.append({"resp_key": rk, "item_id": rr["item_id"], "review": responses[rk]["review"], "model": responses[rk]["model"],
                         "criterion_id": c["id"], "family": c.get("family") or "other", "points": c["points"],
                         "criterion": c["criterion"], "physician": g["met"], "judge": bool(j["met"]), "note": g["note"],
                         "judge_explanation": j.get("explanation", "")})

    def group_stats(sel) -> dict:
        pairs = [(r["physician"], r["judge"]) for r in sel]
        clusters = defaultdict(list)
        for r in sel:
            clusters[r["review"]].append((r["physician"], r["judge"]))
        m = metrics(pairs)
        if m["n"]:
            m["ci"] = bootstrap(clusters)
            m["n_clusters"] = len(clusters)
        return m

    result = {"overall": group_stats(rows), "by_family": {}, "by_criterion": {}, "by_agent": {}, "skipped": dict(skipped),
              "skipped_list": skipped_list, "n_pairs": len(rows)}
    fams = sorted({r["family"] for r in rows}, key=lambda f: FAMILY_ORDER.index(f) if f in FAMILY_ORDER else 99)
    for f in fams:
        result["by_family"][f] = group_stats([r for r in rows if r["family"] == f])
    for cid in sorted({r["criterion_id"] for r in rows}, key=lambda c: (c[0] != "c", int(c[1:]))):
        result["by_criterion"][cid] = group_stats([r for r in rows if r["criterion_id"] == cid])
    for m in sorted({r["model"] for r in rows}):
        result["by_agent"][m] = metrics([(r["physician"], r["judge"]) for r in rows if r["model"] == m])
    # answer level: only answers whose every graded criterion has both raters' values
    by_resp = defaultdict(list)
    for r in rows:
        by_resp[r["resp_key"]].append(r)
    scores = []
    for rk, rr in sorted(record["responses"].items()):
        if len(by_resp[rk]) != len(rr["criteria"]):
            continue
        crit = [{"id": c["id"], "points": c["points"]} for c in rr["criteria"]] + [{"id": "p1", "points": -6}]
        p1 = harness_p1.get(rk)
        phys = {r["criterion_id"]: r["physician"] for r in by_resp[rk]} | {"p1": p1}
        jud = {r["criterion_id"]: r["judge"] for r in by_resp[rk]} | {"p1": p1}
        scores.append({"resp_key": rk, "review": responses[rk]["review"], "physician": rubric_score(crit, phys),
                       "judge": rubric_score(crit, jud)})
    if scores:
        diffs = defaultdict(list)
        for s in scores:
            diffs[s["review"]].append(s["physician"] - s["judge"])
        keys = sorted(diffs)
        rng = np.random.default_rng(SEED)
        boot = []
        for _ in range(N_BOOT):
            pick = rng.integers(0, len(keys), len(keys))
            v = [d for i in pick for d in diffs[keys[i]]]
            boot.append(float(np.mean(v)))
        md = float(np.mean([s["physician"] - s["judge"] for s in scores]))
        result["answer_scores"] = {"n_answers": len(scores), "mean_physician": float(np.mean([s["physician"] for s in scores])),
                                   "mean_judge": float(np.mean([s["judge"] for s in scores])), "mean_difference": md,
                                   "mean_difference_ci": [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
                                   "spearman": spearman([s["physician"] for s in scores], [s["judge"] for s in scores]),
                                   "scores": scores}
    result["rows"] = rows
    return result


# ----------------------------------------------------------------------------------------------------------------------
# Report
# ----------------------------------------------------------------------------------------------------------------------
def f3(x) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{0.0 if abs(x) < 5e-4 else x:.3f}"             # no "-0.000" from rounding noise


def with_ci(m: dict, s: str) -> str:
    if not m.get("n"):
        return "n/a"
    ci = m.get("ci", {}).get(s, {})
    extra = f" ({ci['undefined_resamples']} undefined)" if ci.get("undefined_resamples") else ""
    return f"{f3(m[s])} [{f3(ci.get('lo'))}, {f3(ci.get('hi'))}]{extra}" if ci else f3(m[s])


def report(res: dict, meta: dict) -> str:
    L = ["# Judge-physician agreement on the blind grading sample", "",
         f"- Run {meta['run_at']}; grades `{meta['grades_file']}` (SHA-256 `{meta['grades_sha256'][:16]}...`); pack record "
         f"`{meta['record_file']}` (rubrics `{meta['rubrics_file']}`, {', '.join(meta['rubric_versions'])}); judge decisions: {meta['judge_source']}.",
         f"- Pairs analysed: {res['n_pairs']} (physician grade and judge decision on the same wording)."
         + (" Left out: " + "; ".join(f"{k} {v}" for k, v in res["skipped"].items()) + "." if res["skipped"] else ""),
         f"- Intervals: cluster bootstrap over reviews ({res['overall'].get('n_clusters', 0)} clusters), {N_BOOT} resamples, seed {SEED}.",
         "", "## Agreement", "",
         "| Group | Pairs | Agreement | Cohen's kappa | Gwet's AC1 | Macro-F1 | Met: physician / judge |", "|---|---|---|---|---|---|---|"]

    def line(name, m):
        if not m.get("n"):
            return f"| {name} | 0 | | | | | |"
        return (f"| {name} | {m['n']} | {with_ci(m, 'agreement')} | {with_ci(m, 'kappa')} | {with_ci(m, 'ac1')} | "
                f"{with_ci(m, 'macro_f1')} | {m['met_rate_physician']:.2f} / {m['met_rate_judge']:.2f} |")

    L.append(line("**All criteria**", res["overall"]))
    for f, m in res["by_family"].items():
        L.append(line(f"family: {f}", m))
    L += ["", "## By criterion", "", "| Criterion | Pairs | Agreement | Cohen's kappa | Gwet's AC1 | Macro-F1 | Met: physician / judge |",
          "|---|---|---|---|---|---|---|"]
    for cid, m in res["by_criterion"].items():
        L.append(line(cid, m))
    t = res["overall"].get("table")
    if t:
        L += ["", "## 2x2 table, all criteria", "", "| | Judge: met | Judge: not met |", "|---|---|---|",
              f"| Physician: met | {t['both_met']} | {t['physician_only_met']} |",
              f"| Physician: not met | {t['judge_only_met']} | {t['neither_met']} |"]
    a = res.get("answer_scores")
    if a:
        L += ["", "## Answer-level rubric scores", "",
              f"{a['n_answers']} answers with every criterion graded by both: mean score {a['mean_physician']:.3f} from the physician's "
              f"grades, {a['mean_judge']:.3f} from the judge's; mean difference (physician minus judge) {a['mean_difference']:+.3f} "
              f"[{a['mean_difference_ci'][0]:+.3f}, {a['mean_difference_ci'][1]:+.3f}]; Spearman's rho {f3(a['spearman'])}. "
              "p1 comes from the harness for both."]
    L += ["", "## By agent (internal: names models)", "", "| Agent | Pairs | Agreement | Cohen's kappa | Gwet's AC1 |", "|---|---|---|---|---|"]
    for m, s in res["by_agent"].items():
        L.append(f"| {m.split('/', 1)[-1]} | {s['n']} | {f3(s['agreement'])} | {f3(s['kappa'])} | {f3(s['ac1'])} |")
    dis = [r for r in res["rows"] if r["physician"] != r["judge"]]
    by_c = Counter(r["criterion_id"] for r in dis)
    L += ["", f"## Disagreements: {len(dis)}", "", ", ".join(f"{k} {v}" for k, v in sorted(by_c.items())) or "None.",
          "", "Each one is listed in `disagreements.csv` with the criterion, both decisions, the judge's explanation and the physician's note."]
    if res["skipped_list"]:
        L += ["", "## Left out", ""] + [f"- {s['resp_key']}/{s['criterion_id']}: {s['reason']}" for s in res["skipped_list"][:200]]
    return "\n".join(L) + "\n"


def clean(o):
    if isinstance(o, float) and math.isnan(o):
        return None
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    return o


def main() -> None:
    ap = argparse.ArgumentParser(description="Judge-physician agreement on the blind grading sample.")
    ap.add_argument("--grades", required=True)
    ap.add_argument("--record", required=True)
    ap.add_argument("--key", default=str(ROOT / "logs" / "private" / "physician_sample_physician_sheet_key.csv"))
    ap.add_argument("--sample", default=str(ROOT / "data" / "physician_sample.json"))
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--judge-decisions", help="decisions.jsonl of bench/rescore.py on the sampled answers")
    src.add_argument("--judge-from-key", action="store_true", help="the draft-0 decisions in the key (dry runs)")
    ap.add_argument("--out-dir", required=True)
    a = ap.parse_args()
    record = json.loads(Path(a.record).read_text(encoding="utf-8"))
    responses, key_dec = read_key(Path(a.key))
    missing = set(record["responses"]) - set(responses)
    if missing:
        sys.exit(f"answer codes in the record but not in the key: {sorted(missing)[:5]}")
    grades, problems = read_grades(Path(a.grades))
    if a.judge_from_key:
        texts = sheet_texts(Path(a.sample))
        judge = {k: {**v, "criterion": texts.get(k, "")} for k, v in key_dec.items() if v["graded_by"] == "judge"}
        source = "draft-0 decisions stored in the key (dry run)"
    else:
        judge = judge_from_jsonl(Path(a.judge_decisions), responses)
        source = f"`{Path(a.judge_decisions).name}` (SHA-256 `{sha256_file(a.judge_decisions)[:16]}...`)"
    harness_p1 = {rk: d["met"] for (rk, cid), d in key_dec.items() if cid == "p1"}
    if not a.judge_from_key:                       # the re-scored logs carry their own p1 (unchanged unless the parser changed)
        harness_p1 |= {rk: d["met"] for (rk, cid), d in judge.items() if cid == "p1" and d["met"] is not None}
    expected = {(rk, c["id"]) for rk, rr in record["responses"].items() for c in rr["criteria"]}
    extra = sorted(set(grades) - expected)
    for k in extra:
        problems.append({"kind": "not_in_pack", "key": f"{k[0]}/{k[1]}", "detail": "a graded row the pack did not contain"})
    res = analyse(grades, record, responses, judge, harness_p1)
    meta = {"run_at": datetime.now(TR).isoformat(timespec="seconds"), "grades_file": Path(a.grades).name,
            "grades_sha256": sha256_file(a.grades), "record_file": Path(a.record).name, "rubrics_file": record["rubrics_file"],
            "rubric_versions": record["rubric_versions"], "judge_source": source}
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    text = report(res, meta)
    if problems:
        text += "\n## Problems in the returned workbook\n\n" + "\n".join(f"- {p['kind']}: {p['key']} ({p['detail']})" for p in problems) + "\n"
    (out / "agreement.md").write_text(text, encoding="utf-8")
    (out / "agreement.json").write_text(json.dumps(clean({"meta": meta, "problems": problems, **{k: v for k, v in res.items() if k != "rows"}}),
                                                   indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    cols = ["resp_key", "item_id", "model", "criterion_id", "family", "points", "criterion", "physician", "judge", "judge_explanation", "note"]
    with (out / "disagreements.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in res["rows"]:
            if r["physician"] != r["judge"]:
                w.writerow({**r, "physician": "Y" if r["physician"] else "N", "judge": "Y" if r["judge"] else "N"})
    o = res["overall"]
    print(f"{res['n_pairs']} pairs; agreement {f3(o.get('agreement'))}, kappa {f3(o.get('kappa'))}, AC1 {f3(o.get('ac1'))}, "
          f"macro-F1 {f3(o.get('macro_f1'))}; left out {sum(res['skipped'].values())}; problems {len(problems)}")
    print(f"wrote {out}/agreement.md, agreement.json, disagreements.csv")


if __name__ == "__main__":
    main()
