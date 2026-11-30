"""Copy the sampled answers out of the evaluation logs, to re-score only those (RUNPLAN item 1, B6).

The physician's grading sample (data/physician_sample.json) holds 52 answers; re-judging them with the v1.0 rubrics needs
only their samples (about 550 judge calls), not the whole matrix. This script reads the private key (answer code to model,
item, epoch and log), keeps those samples in each source log, writes the reduced logs to --dst under the same file names,
and reads them back to compare every answer with its SHA-256 in the frozen manifest. Nothing is re-scored here.

Usage (repo root, env eab):
  python bench/subset_logs.py --src logs/matrix-open-v3 --dst logs/physician-sample [--dry-score]
Then, in step B6 (one judge-heavy job at a time):
  mkdir -p logs/physician-sample-v1 && cp data/rubrics_v1.0.json logs/physician-sample-v1/rubrics_frozen_<first 8 of its sha256>.json
  python bench/rescore.py --src logs/physician-sample --dst logs/physician-sample-v1 \
      --rubric logs/physician-sample-v1/rubrics_frozen_<sha8>.json
(the frozen copy gives the re-scored logs an unambiguous rubric_version, since data/rubrics_v1.0.json changes after part 2).
--dry-score runs Inspect's score() on the reduced logs with a scorer that calls no model, to show that re-scoring works on
them (epochs, reducers); nothing is written by it.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from inspect_ai.log import read_eval_log, write_eval_log

ROOT = Path(__file__).resolve().parents[1]


def sha256_text(t: str) -> str:
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser(description="Copy the sampled answers out of the evaluation logs.")
    ap.add_argument("--src", default="logs/matrix-open-v3")
    ap.add_argument("--dst", default="logs/physician-sample")
    ap.add_argument("--sample", default="data/physician_sample.json")
    ap.add_argument("--key", default="logs/private/physician_sample_physician_sheet_key.csv")
    ap.add_argument("--dry-score", action="store_true")
    a = ap.parse_args()
    src, dst = ROOT / a.src, ROOT / a.dst
    manifest = json.loads((ROOT / a.sample).read_text(encoding="utf-8"))
    answer_sha = {r["resp_key"]: r["answer_sha256"] for r in manifest["responses"]}
    wanted: dict[str, dict[tuple[str, int], str]] = defaultdict(dict)     # log file -> (item, epoch) -> answer code
    models: dict[str, str] = {}
    with (ROOT / a.key).open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            wanted[r["log"]][(r["item_id"], int(r["epoch"]))] = r["resp_key"]
            if models.setdefault(r["log"], r["model"]) != r["model"]:
                sys.exit(f"{r['log']}: more than one model in one log")
    dst.mkdir(parents=True, exist_ok=True)
    total = 0
    for name, want in sorted(wanted.items()):
        log = read_eval_log(str(src / name))
        if log.eval.model != models[name]:
            sys.exit(f"{name}: model {log.eval.model}, the key says {models[name]}")
        kept = [s for s in (log.samples or []) if (str(s.id), s.epoch) in want]
        if len(kept) != len(want):
            sys.exit(f"{name}: {len(kept)} of {len(want)} sampled answers found")
        log.samples = kept
        write_eval_log(log, str(dst / name))
        total += len(kept)
        print(f"{name}: kept {len(kept)} of the sampled answers ({log.eval.model.split('/', 1)[-1]})")
    bad = []
    for name, want in sorted(wanted.items()):
        back = read_eval_log(str(dst / name))
        for s in back.samples or []:
            rk = want[(str(s.id), s.epoch)]
            sc = (s.scores or {}).get("rubric_scorer")
            ans = (sc.answer if sc and sc.answer is not None else (s.output.completion if s.output else "")) or ""
            if sha256_text(ans) != answer_sha[rk]:
                bad.append(rk)
    if bad or total != len(answer_sha):
        sys.exit(f"check failed: {total} answers written, {len(answer_sha)} in the manifest; changed: {bad}")
    print(f"wrote {total} answers in {len(wanted)} logs to {dst.relative_to(ROOT)}; every answer matches its frozen hash")
    if a.dry_score:
        from inspect_ai import score
        from inspect_ai.scorer import Score, mean, scorer

        @scorer(metrics={"rubric_score": [mean()]})
        def no_call_scorer():
            async def s(state, target):
                return Score(value={"rubric_score": 1.0}, answer=state.output.completion or "")
            return s

        for name in sorted(wanted):
            log = read_eval_log(str(dst / name))
            new = score(log, [no_call_scorer()], action="overwrite", display="none")
            n_scored = sum(1 for s in new.samples or [] if s.scores)
            print(f"  dry score {name}: status {new.status}, {n_scored} of {len(new.samples or [])} samples scored, no model called")


if __name__ == "__main__":
    main()
