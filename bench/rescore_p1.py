"""Recompute the harness-scored p1 (and therefore the rubric score) of existing logs without any judge call.

Why: p1 is computed by the harness from the identifiers cited in the answer and the identifiers retrieved in the session;
when the citation parser changes (rubric_scorer_v3, 25 Oct 2026: markdown emphasis and brackets glued to a DOI), the judge's
decisions on c1 to c8 and p2 to p5 are unchanged, so re-judging is wasted work and would compete with running evaluations
for the judge. This script re-parses the stored answer, recomputes p1, the penalties, the families and the score, stamps the
new scorer version and writes the log to --dst under the same file name. The eval-level metrics in the log header are left
as they were (bench/summarize.py recomputes everything from the samples). A diff of every changed decision is printed.

Usage: python bench/rescore_p1.py --src logs/matrix-open --dst logs/matrix-open-v3
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from inspect_ai.log import read_eval_log, write_eval_log

from bench.evidence_bench import SCORER_NAME, SCORER_VERSION, rubric_points
from bench.tools import cited_identifiers, unretrieved_citations


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--dst", required=True)
    a = ap.parse_args()
    dst = Path(a.dst)
    dst.mkdir(parents=True, exist_ok=True)
    totals = Counter()
    for path in sorted(Path(a.src).glob("*.eval")):
        log = read_eval_log(str(path))
        flips = []
        for s in log.samples or []:
            sc = (s.scores or {}).get(SCORER_NAME)
            if not sc or not sc.metadata:
                continue
            md = sc.metadata
            answer = sc.answer if sc.answer is not None else (s.output.completion if s.output else "")
            cited = cited_identifiers(answer or "")
            retrieved = md.get("retrieved") or []
            unretrieved = unretrieved_citations(cited, retrieved)
            details = md["criteria"]
            old_p1 = next((d["met"] for d in details if d["id"] == "p1"), None)
            for d in details:
                if d["id"] == "p1":
                    d["met"] = bool(unretrieved)
                    d["raw"] = "harness"
                    d["explanation"] = (f"harness: cited identifiers not retrieved in the session: {', '.join(unretrieved)}" if unretrieved
                                        else f"harness: every cited identifier ({len(cited)}) was retrieved in the session")
            criteria = [{"id": d["id"], "criterion": d.get("criterion", ""), "points": d["points"], "family": d.get("family"), "active": True} for d in details]
            decisions = {d["id"]: d["met"] for d in details}
            pts = rubric_points(criteria, decisions)
            old_score = sc.value["rubric_score"] if isinstance(sc.value, dict) else None
            sc.value = {"rubric_score": pts["rubric_score"], "penalty_hit": float(bool(pts["penalties_hit"])),
                        "n_criteria_met": float(sum(1 for d in details if d["met"] is True)),
                        "n_unparseable": float(sum(1 for d in details if d["met"] is None))}
            flags = " ".join(f"{d['id']}={'Y' if d['met'] else ('?' if d['met'] is None else 'N')}" for d in details)
            sc.explanation = f"{pts['achieved_positive']:g}/{pts['total_positive']:g} positive points, penalties {pts['penalty_points']:g}; {flags}"
            md.update({k: pts[k] for k in ("achieved_positive", "penalty_points", "total_positive", "families", "penalties_hit")})
            md.update({"cited": cited, "cited_unretrieved": unretrieved, "scorer_version": SCORER_VERSION, "criteria": details})
            new_p1 = bool(unretrieved)
            totals["samples"] += 1
            if old_p1 != new_p1 or old_score != pts["rubric_score"]:
                flips.append((s.id, s.epoch, old_p1, new_p1, old_score, pts["rubric_score"], unretrieved))
        write_eval_log(log, str(dst / path.name))
        totals["flips"] += len(flips)
        print(f"{path.name[:46]} {log.eval.model.split('/')[-1]}: {len(log.samples or [])} samples, {len(flips)} changed")
        for f in flips:
            print(f"   {f[0]} epoch {f[1]}: p1 {f[2]} -> {f[3]}, score {f[4]:.3f} -> {f[5]:.3f}; still unretrieved: {f[6] or 'none'}")
    print(f"done: {totals['samples']} samples re-scored for p1, {totals['flips']} changed; scorer stamped '{SCORER_VERSION[:22]}...'")


if __name__ == "__main__":
    main()
