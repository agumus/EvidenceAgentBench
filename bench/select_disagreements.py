"""Draw judge-to-judge disagreements for reading by a fixed rule (item 5; run guide section 5).

From decisions.jsonl files of bench/rescore.py (the second judge's `met` against the judge of record's `original_met`),
p1 and the rollouts in --unanswered left out, the disagreeing rows are split by direction (second judge met / judge of
record met), each direction is sorted by sample id, criterion id, agent, log and epoch, and every k-th row is taken,
k = floor(n / per_direction), starting at the first: rows 0, k, 2k, ... The question, the submitted answer and the
identifiers retrieved in the session are copied from the source logs (--src) so that the reader sees what the judges saw.
CPU only (eab environment: reads Inspect logs).

Usage (repo root):
  python bench/select_disagreements.py --decisions logs/judge2-sample-laguna/decisions.jsonl logs/judge2-cleanroom-laguna/decisions.jsonl \
      --src logs/physician-sample logs/judge2-cleanroom-src --unanswered logs/judge2-cleanroom-src/unanswered.json \
      --per-direction 10 --out logs/judge2-disagreements/selection.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from inspect_ai.log import read_eval_log  # noqa: E402

from bench.evidence_bench import format_retrieved, retrieved_identifiers  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--decisions", nargs="+", required=True)
    ap.add_argument("--src", nargs="+", required=True, help="directories holding the source logs named in the decisions")
    ap.add_argument("--unanswered", default=None)
    ap.add_argument("--per-direction", type=int, default=10)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    skip = {(x[0], x[1], int(x[2])) for x in json.loads(Path(a.unanswered).read_text())} if a.unanswered else set()
    rows = []
    for p in a.decisions:
        for line in Path(p).read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if (r["criterion_id"] != "p1" and r.get("original_met") is not None and r.get("met") is not None
                        and r["met"] != r["original_met"] and (r["log"], r["sample_id"], int(r["epoch"])) not in skip):
                    rows.append(r)
    picked = []
    for direction, met in (("second judge met, judge of record not met", True), ("judge of record met, second judge not met", False)):
        d = sorted((r for r in rows if r["met"] is met), key=lambda r: (r["sample_id"], r["criterion_id"], r["model"], r["log"], int(r["epoch"])))
        k = max(1, len(d) // a.per_direction)
        sel = d[::k][:a.per_direction]
        print(f"{direction}: {len(d)} disagreements; rows 0, {k}, {2 * k}, ... taken; {len(sel)} selected")
        picked += [(direction, r) for r in sel]
    logs = {}
    out = []
    for i, (direction, r) in enumerate(picked, 1):
        path = next((Path(s) / r["log"] for s in a.src if (Path(s) / r["log"]).exists()), None)
        if path is None:
            sys.exit(f"source log {r['log']} not found in {a.src}")
        if path not in logs:
            logs[path] = read_eval_log(str(path))
        s = next(x for x in logs[path].samples if str(x.id) == r["sample_id"] and x.epoch == int(r["epoch"]))
        out.append({"id": f"D{i:02d}", "direction": direction, "task": r["task"], "agent": r["model"].split("/")[-1],
                    "sample_id": r["sample_id"], "epoch": r["epoch"], "criterion_id": r["criterion_id"], "points": r["points"],
                    "criterion": r["criterion"], "question": s.input if isinstance(s.input, str) else str(s.input),
                    "answer": s.output.completion or "", "retrieved": format_retrieved(retrieved_identifiers(s.messages)),
                    "second_judge": r["judge"], "second_judge_met": r["met"], "second_judge_explanation": r["explanation"],
                    "judge_of_record": r["original_judge"], "judge_of_record_met": r["original_met"],
                    "judge_of_record_explanation": r["original_explanation"]})
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {len(out)} rows to {a.out}")


if __name__ == "__main__":
    main()
