"""Blind a disagreement selection (bench/select_disagreements.py) for reading, and unblind the reader's classes.

blind:   python bench/blind_disagreements.py blind --selection S.json --blinded B.json --key K.json
         Each row's two verdicts become "A" and "B" in a seeded random order (seed 7); judge names and the direction
         are removed, so the reader cannot tell which verdict is the judge of record's. The key is written separately.
unblind: python bench/blind_disagreements.py unblind --key K.json --classes C.json --out R.json
         C.json: a list of {"id", "class": "A"|"B"|"ambiguous", "reason"}; R.json adds whose verdict was judged right
         (second judge, judge of record, or ambiguous) and the counts per direction.
Plain Python; no model call.
"""
from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path


def blind(a) -> None:
    rows = json.loads(Path(a.selection).read_text(encoding="utf-8"))
    rng = random.Random(7)
    blinded, key = [], {}
    for r in rows:
        rec = {"met": r["judge_of_record_met"], "explanation": r["judge_of_record_explanation"]}
        sec = {"met": r["second_judge_met"], "explanation": r["second_judge_explanation"]}
        a_is_record = rng.random() < 0.5
        va, vb = (rec, sec) if a_is_record else (sec, rec)
        key[r["id"]] = {"A": "judge of record" if a_is_record else "second judge", "B": "second judge" if a_is_record else "judge of record",
                        "direction": r["direction"], "sample_id": r["sample_id"], "criterion_id": r["criterion_id"], "agent": r["agent"],
                        "task": r["task"], "second_judge": r["second_judge"], "judge_of_record": r["judge_of_record"]}
        blinded.append({"id": r["id"], "condition": "Open" if r["task"] == "evidence_open" else "Clean-room", "criterion_id": r["criterion_id"],
                        "points": r["points"], "criterion": r["criterion"], "question": r["question"], "answer": r["answer"],
                        "retrieved_identifiers": r["retrieved"],
                        "verdict_A": {"criteria_met": va["met"], "explanation": va["explanation"]},
                        "verdict_B": {"criteria_met": vb["met"], "explanation": vb["explanation"]}})
    Path(a.blinded).write_text(json.dumps(blinded, indent=1, ensure_ascii=False), encoding="utf-8")
    Path(a.key).write_text(json.dumps(key, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"blinded {len(blinded)} rows; A is the judge of record in {sum(1 for k in key.values() if k['A'] == 'judge of record')}")


def unblind(a) -> None:
    key = json.loads(Path(a.key).read_text(encoding="utf-8"))
    classes = {c["id"]: c for c in json.loads(Path(a.classes).read_text(encoding="utf-8"))}
    if set(classes) != set(key):
        raise SystemExit(f"ids differ: missing {sorted(set(key) - set(classes))}, extra {sorted(set(classes) - set(key))}")
    rows, counts = [], Counter()
    for i, k in key.items():
        c = classes[i]["class"]
        if c not in ("A", "B", "ambiguous"):
            raise SystemExit(f"{i}: class must be A, B or ambiguous, not {c!r}")
        who = "ambiguous" if c == "ambiguous" else k[c]
        rows.append({"id": i, **{x: k[x] for x in ("direction", "task", "agent", "sample_id", "criterion_id")}, "right": who,
                     "reason": classes[i].get("reason", "")})
        counts[(k["direction"], who)] += 1
    by_dir = {}
    for (d, who), n in counts.items():
        by_dir.setdefault(d, {})[who] = n
    totals = Counter(r["right"] for r in rows)
    out = {"second_judge": next(iter(key.values()))["second_judge"], "judge_of_record": next(iter(key.values()))["judge_of_record"],
           "n": len(rows), "right": dict(totals), "by_direction": by_dir, "rows": rows,
           "note": "A reading aid, not a statistic: an AI reader (Claude Opus 5.5), blind to which verdict was the judge of record's, "
                   "judged which verdict followed the criterion and the grader instructions."}
    Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"right": dict(totals), "by_direction": by_dir}, indent=1))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("blind"); b.add_argument("--selection", required=True); b.add_argument("--blinded", required=True); b.add_argument("--key", required=True)
    u = sub.add_parser("unblind"); u.add_argument("--key", required=True); u.add_argument("--classes", required=True); u.add_argument("--out", required=True)
    a = ap.parse_args()
    blind(a) if a.cmd == "blind" else unblind(a)


if __name__ == "__main__":
    main()
