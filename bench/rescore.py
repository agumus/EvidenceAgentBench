"""Re-score existing eval logs with a judge and a rubric file, without re-running the agents (Part 3.5.5).

For every .eval log in --src, the agents' transcripts are read back (inspect_ai.log.read_eval_log), the per-sample
retrieved-identifier list is rebuilt from the stored tool results, every ACTIVE criterion is judged again with
bench.evidence_bench.rubric_scorer through inspect_ai.score(..., action="overwrite"), and the re-scored log is written
to --dst under the same file name. A decisions.jsonl in --dst holds one line per (sample, epoch, criterion) with the
new decision and, when the source log carried a rubric_scorer score, the original decision; the agreement between the
two is printed.

Usage (repo root):
  python bench/rescore.py --src logs/dev --dst logs/dev-rescored --judge ollama/gemma4:31b-mlx-ctx64k
  python bench/rescore.py --src logs/run01-open --dst logs/run01-open-v1 --judge openai/gpt-4.1 --rubric data/rubrics_v1.0.json
Options: --judge-effort (none|low|medium|high, default none), --no-cache (call the judge even when a cached verdict
exists; the default reuses Inspect's model cache, so re-scoring with an unchanged judge and prompt costs nothing).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:      # run as `python bench/rescore.py`: make `bench` importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from inspect_ai import score
from inspect_ai.log import EvalLog, read_eval_log, write_eval_log

from bench.evidence_bench import DEFAULT_JUDGE, SCORER_NAME, rubric_scorer

ROOT = Path(__file__).resolve().parents[1]


def decisions(log: EvalLog, which: str) -> dict[tuple, dict]:
    """(sample id, epoch, criterion id) to the judge's decision for the rubric_scorer score of every sample."""
    out = {}
    for s in log.samples or []:
        sc = (s.scores or {}).get(SCORER_NAME)
        if not sc or not sc.metadata:
            continue
        for d in sc.metadata.get("criteria", []):
            out[(str(s.id), s.epoch, d["id"])] = {
                "met": d.get("met"), "explanation": d.get("explanation"), "points": d.get("points"), "family": d.get("family"),
                "criterion": d.get("criterion"), "judge": sc.metadata.get("judge"),
                "judge_prompt_version": sc.metadata.get("judge_prompt_version"), "rubric_version": sc.metadata.get("rubric_version"),
                "rubric_score": (sc.value or {}).get("rubric_score") if isinstance(sc.value, dict) else sc.value, "which": which}
    return out


def rescore_file(path: Path, dst: Path, judge: str, rubric: str | None, effort: str, cache: bool) -> tuple[EvalLog, EvalLog]:
    log = read_eval_log(str(path))
    if log.status != "success":
        print(f"skip {path.name}: status {log.status}")
    scorer = rubric_scorer(judge=judge, rubric_path=rubric, judge_effort=effort, judge_cache=cache,
                           condition=(log.eval.metadata or {}).get("condition"))
    new = score(log, [scorer], action="overwrite", display="plain")
    dst.mkdir(parents=True, exist_ok=True)
    write_eval_log(new, str(dst / path.name))
    return log, new


def main() -> None:
    ap = argparse.ArgumentParser(description="Re-score EvidenceAgentBench logs with a judge and rubric file; no agent re-run.")
    ap.add_argument("--src", required=True, help="directory with .eval logs")
    ap.add_argument("--dst", required=True, help="directory for the re-scored logs and decisions.jsonl")
    ap.add_argument("--judge", default=DEFAULT_JUDGE)
    ap.add_argument("--rubric", default=None, help="rubrics file overriding the rubric stored in each sample")
    ap.add_argument("--judge-effort", default="none")
    ap.add_argument("--no-cache", action="store_true", help="bypass Inspect's model cache for the judge calls")
    args = ap.parse_args()
    src, dst = Path(args.src), Path(args.dst)
    files = sorted(src.glob("*.eval"))
    if not files:
        sys.exit(f"no .eval logs in {src}")
    rows, agree, compared, disagreements, score_pairs = [], 0, 0, [], []
    for path in files:
        old, new = rescore_file(path, dst, args.judge, args.rubric, args.judge_effort, not args.no_cache)
        before, after = decisions(old, "original"), decisions(new, "rescored")
        for key, d in after.items():
            o = before.get(key)
            rows.append({"log": path.name, "model": new.eval.model, "task": new.eval.task, "sample_id": key[0], "epoch": key[1],
                         "criterion_id": key[2], **{k: d[k] for k in ("criterion", "points", "family", "met", "explanation",
                                                                      "judge", "judge_prompt_version", "rubric_version")},
                         "original_met": o["met"] if o else None, "original_judge": o["judge"] if o else None,
                         "original_explanation": o["explanation"] if o else None})
            if o is not None:
                compared += 1
                if o["met"] == d["met"]:
                    agree += 1
                else:
                    disagreements.append((key, o["met"], d["met"]))
        for s in new.samples or []:
            o = next((x for x in (old.samples or []) if x.id == s.id and x.epoch == s.epoch), None)
            ov = (o.scores or {}).get(SCORER_NAME) if o else None
            nv = (s.scores or {}).get(SCORER_NAME)
            score_pairs.append((s.id, s.epoch, ov.value.get("rubric_score") if ov and isinstance(ov.value, dict) else None,
                                nv.value.get("rubric_score") if nv and isinstance(nv.value, dict) else None))
        print(f"re-scored {path.name} -> {dst / path.name}")
    out = dst / "decisions.jsonl"
    with out.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"decisions: {out} ({len(rows)} criterion decisions)")
    for sid, ep, a, b in score_pairs:
        print(f"  {sid} epoch {ep}: rubric_score original={a if a is None else round(a, 3)} rescored={b if b is None else round(b, 3)}")
    if compared:
        print(f"agreement with the original decisions: {agree}/{compared} ({agree / compared:.1%})")
        for key, a, b in disagreements:
            print(f"  differs: sample {key[0]} epoch {key[1]} {key[2]}: original={a} rescored={b}")
    else:
        print("no original rubric_scorer decisions to compare with")


if __name__ == "__main__":
    main()
