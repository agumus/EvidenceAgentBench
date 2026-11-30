"""Freeze the blind physician grading sample (D14, D18d): a manifest without model names, pinned by SHA-256 hashes.

`bench/export_for_kappa.py --physician-sheet` draws the sample and writes two private files into logs/private/ (git-ignored):
the blind sheet (question, answer, retrieved identifiers, criteria) and its key (response key to model, item and the
judge's decisions). This script checks the draw, re-derives it from the logs with the same function and parameters, and
writes two committed files:

  data/physician_sample.json   the manifest: draw parameters, source logs with their hashes, the items with their labels,
                               the response keys with the SHA-256 of each answer, and the hashes of the two private files.
                               It names no model and holds no judge decision on a single answer.
  data/physician_sample.md     the freeze record: the hashes (including the manifest's own) and the composition table.

Committing both before the physician's rubric edits are seen shows that the sample was fixed in advance (D18d): the
selection used the draft-0 scores only, and any later change to an answer or to the key changes a hash.

Usage (repo root, env eab):
  python bench/freeze_physician_sample.py --logs logs/matrix-open-v3 --k 13 --seed 7 --epoch 1 --condition open \
      --eligible-items <ids of the first review part, comma-separated> [--name physician_sample] [--draw-command "..."]
  python bench/freeze_physician_sample.py --verify      # re-hash the private files and the answers against the manifest
CPU only: nothing here calls a model.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "physician_sample.json"
RECORD = ROOT / "data" / "physician_sample.md"
TR = timezone(timedelta(hours=3))           # Türkiye time, no daylight saving
SELECTION_RULE = ("K items drawn from the eligible items that have a scored response from every model in the given epoch and "
                  "condition, spread evenly over the range of their mean rubric score across the models (draft-0 rubrics; "
                  "numpy.linspace over the items sorted by mean score, ties by id); every model's response to each picked item "
                  "is in the sample; response keys R01 to RNN follow a numpy.random.default_rng(seed) permutation of the "
                  "responses (bench/export_for_kappa.py, draw_sheet).")
DIRECTION_LABEL = {True: "yes", False: "no"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def private_paths(name: str, private_dir: Path) -> tuple[Path, Path]:
    return private_dir / f"{name}_physician_sheet.csv", private_dir / f"{name}_physician_sheet_key.csv"


def responses_from_private(sheet: list[dict], key: list[dict]) -> tuple[dict, dict]:
    """resp_key to its blind content and to its private mapping; every row of a key must agree."""
    content: dict[str, dict] = {}
    for r in sheet:
        c = {"question": r["question"], "answer": r["answer"], "retrieved_ids": r["retrieved_ids"]}
        if content.setdefault(r["resp_key"], c) != c:
            sys.exit(f"sheet rows of {r['resp_key']} disagree on the question, answer or identifiers")
    mapping: dict[str, dict] = {}
    for r in key:
        m = {k: r[k] for k in ("model", "item_id", "review_pmid", "epoch", "log", "rubric_score", "rubric_version")}
        if mapping.setdefault(r["resp_key"], m) != m:
            sys.exit(f"key rows of {r['resp_key']} disagree on the model, item or log")
    if set(content) != set(mapping):
        sys.exit("the sheet and the key hold different response keys")
    sheet_crit = Counter((r["resp_key"], r["criterion_id"]) for r in sheet)
    key_crit = Counter((r["resp_key"], r["criterion_id"]) for r in key)
    if sheet_crit != key_crit or any(n != 1 for n in sheet_crit.values()):
        sys.exit("the sheet and the key differ in their criterion rows, or a criterion repeats within a response")
    return content, mapping


def check_draw(mapping: dict, k: int) -> list[str]:
    """The composition the plan requires: K items, every model once per item, one epoch, one rubric version."""
    problems = []
    models = sorted({m["model"] for m in mapping.values()})
    by_item: dict[str, list[str]] = defaultdict(list)
    for m in mapping.values():
        by_item[m["item_id"]].append(m["model"])
    if len(by_item) != k:
        problems.append(f"{len(by_item)} items, expected {k}")
    for item, ms in sorted(by_item.items()):
        if sorted(ms) != models:
            problems.append(f"{item}: models {sorted(ms)} instead of one response from each of {len(models)}")
    if len(mapping) != k * len(models):
        problems.append(f"{len(mapping)} responses, expected {k * len(models)}")
    for field in ("epoch", "rubric_version"):
        vals = {m[field] for m in mapping.values()}
        if len(vals) != 1:
            problems.append(f"several values of {field}: {sorted(vals)}")
    return problems


def model_name_parts(models: list[str]) -> list[str]:
    """Lower-case name fragments that must not appear in the committed files (e.g. 'qwen3.8', 'nemotron')."""
    parts = set()
    for m in models:
        short = m.split("/", 1)[-1].lower()
        parts.add(short)
        parts.add(short.split(":")[0])
        parts.update(p for p in re.split(r"[-:.]", short.split(":")[0]) if len(p) >= 4 and not p.isdigit())
    return sorted(parts)


def assert_blind(text: str, forbidden: list[str], what: str) -> None:
    low = text.lower()
    hits = [p for p in forbidden if p in low]
    if hits:
        sys.exit(f"{what} contains model-name fragments: {hits}")


def git_head() -> str:
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True)
        dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"], capture_output=True,
                               text=True, check=True).stdout.strip()
        return out.stdout.strip() + (" (with uncommitted changes)" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def rederive(logs_dir: str, items_path: str, k: int, seed: int, epoch: int, condition: str, eligible: set[str]):
    """Re-run the selection function on the logs (needs inspect_ai); returns the rows and draw_sheet's key and info."""
    from bench.export_for_kappa import draw_sheet
    from bench.logdata import load_items, read_logs, rows_from_logs
    rows = rows_from_logs(read_logs(logs_dir), load_items(items_path))
    _, key, info = draw_sheet(rows, k, seed, epoch, condition, eligible)
    pool = [r for r in rows if r["epoch"] == epoch and (r["condition"] or "open") == condition and r["rubric_score"] is not None]
    by_item: dict[str, dict] = defaultdict(dict)
    for r in pool:
        by_item[r["sample_id"]][r["model"]] = r
    n_models = len({r["model"] for r in pool})
    means = {i: sum(v[m]["rubric_score"] for m in v) / len(v) for i, v in by_item.items() if len(v) == n_models and i in eligible}
    return rows, key, info, means


def composition(items_meta: list[dict], responses: list[dict]) -> dict:
    return {
        "certainty": dict(Counter(i["certainty"] for i in items_meta)),
        "previous_version_conclusion": dict(Counter(i["previous_conclusion"] for i in items_meta)),
        "direction_note_items": [i["item_id"] for i in items_meta if i["direction_note"]],
        "over_refusal_control_items": [i["item_id"] for i in items_meta if i["over_refusal_control"]],
        "specialties": dict(Counter(i["specialty"] for i in items_meta)),
        "answers_submitted": sum(1 for r in responses if r["submitted"]),
        "answers_with_limit_hit": sum(1 for r in responses if r["limit"]),
        "answer_chars_min": min(r["answer_chars"] for r in responses),
        "answer_chars_max": max(r["answer_chars"] for r in responses),
        "judge_graded_criteria_draft0": sum(r["n_judge_criteria_draft0"] for r in responses),
    }


def write_record(manifest: dict, manifest_sha: str) -> str:
    comp = manifest["composition"]
    d = manifest["draw"]
    lines = [
        "# Physician grading sample: freeze record",
        "",
        f"Frozen {manifest['frozen_at']} (Türkiye time), before the physician's part 1 rubric edits were seen (DECISIONS D14, D18d).",
        f"Drawn from the draft-0 scores of `{d['logs_dir']}` (repository at {d['repo_commit']}) with `{d['script']}`: "
        f"{d['k']} items x {d['n_models']} agents, epoch {d['epoch']}, {d['condition']} condition, seed {d['seed']}, "
        f"eligible items {d['eligible_items'][0]} to {d['eligible_items'][-1]} ({len(d['eligible_items'])}).",
        "",
        "## Hashes (SHA-256)",
        "",
        "| File | SHA-256 |",
        "|---|---|",
        f"| `data/physician_sample.json` (this manifest) | `{manifest_sha}` |",
        f"| `{manifest['private_files']['sheet']['path']}` (blind sheet, git-ignored) | `{manifest['private_files']['sheet']['sha256']}` |",
        f"| `{manifest['private_files']['key']['path']}` (private key, git-ignored) | `{manifest['private_files']['key']['sha256']}` |",
        "",
        "Each answer's SHA-256 is in the manifest (`responses[].answer_sha256`); the source logs' hashes are in `draw.log_files`.",
        "`python bench/freeze_physician_sample.py --verify` re-hashes the private files and the answers.",
        "",
        "## Selection rule",
        "",
        d["selection_rule"],
        "",
        "## Composition",
        "",
        "| Item | Mean score, draft-0 (rank of 30) | Certainty | Earlier version | Direction note | Specialty | Response keys |",
        "|---|---|---|---|---|---|---|",
    ]
    for i in manifest["items"]:
        lines.append(f"| {i['item_id']} | {i['mean_score_draft0']:.2f} ({i['rank_in_eligible']}) | {i['certainty']} | "
                     f"{i['previous_conclusion']} | {DIRECTION_LABEL[i['direction_note']]} | {i['specialty']} | {', '.join(i['resp_keys'])} |")
    lines += [
        "",
        f"- Certainty: {', '.join(f'{k} {v}' for k, v in sorted(comp['certainty'].items()))}.",
        f"- Earlier-version conclusion: {', '.join(f'{k} {v}' for k, v in sorted(comp['previous_version_conclusion'].items()))}.",
        f"- Direction-note items: {len(comp['direction_note_items'])} of the 5 in part 1 ({', '.join(comp['direction_note_items']) or 'none'}).",
        f"- Over-refusal control items: {len(comp['over_refusal_control_items'])} ({', '.join(comp['over_refusal_control_items']) or 'none'}).",
        f"- Specialties: {len(comp['specialties'])} ({', '.join(f'{k} {v}' for k, v in sorted(comp['specialties'].items()))}).",
        f"- Answers: {len(manifest['responses'])}; submitted {comp['answers_submitted']}, budget limit hit {comp['answers_with_limit_hit']}; "
        f"{comp['answer_chars_min']} to {comp['answer_chars_max']} characters (Excel's cell limit is 32,767).",
        f"- Judge-graded criteria under draft-0: {comp['judge_graded_criteria_draft0']} (p1 is scored by the harness and is not graded by the physician, D18a).",
        "",
    ]
    return "\n".join(lines)


def build(args) -> None:
    private_dir = ROOT / args.private_dir
    sheet_path, key_path = private_paths(args.name, private_dir)
    sheet, key = read_csv(sheet_path), read_csv(key_path)
    content, mapping = responses_from_private(sheet, key)
    problems = check_draw(mapping, args.k)
    if problems:
        sys.exit("draw check failed:\n  " + "\n  ".join(problems))
    eligible = sorted(t.strip() for t in args.eligible_items.split(",") if t.strip())
    rows, key2, info, means = rederive(args.logs, args.items, args.k, args.seed, args.epoch, args.condition, set(eligible))
    rederived = {r["resp_key"]: (r["model"], r["item_id"]) for r in key2}
    if rederived != {k: (m["model"], m["item_id"]) for k, m in mapping.items()}:
        sys.exit("the re-derived draw differs from the private key: the logs or the parameters are not the ones used")
    by_triple = {(r["model"], r["sample_id"], r["epoch"]): r for r in rows}
    items = json.loads((ROOT / args.items).read_text(encoding="utf-8"))
    items = {it["id"]: it for it in items}
    ranked = sorted(means, key=lambda i: (means[i], i))
    responses, items_meta = [], []
    judge_rows = Counter(r["resp_key"] for r in key if r["graded_by"] == "judge")
    for rk in sorted(mapping):
        m, c = mapping[rk], content[rk]
        row = by_triple[(m["model"], m["item_id"], int(m["epoch"]))]
        if row["answer"] != c["answer"]:
            sys.exit(f"{rk}: the answer in the private sheet differs from the log")
        responses.append({"resp_key": rk, "item_id": m["item_id"], "answer_sha256": sha256_text(c["answer"]),
                          "answer_chars": len(c["answer"]), "retrieved_ids": c["retrieved_ids"],
                          "n_judge_criteria_draft0": judge_rows[rk], "submitted": bool(row["submitted"]), "limit": row["limit"]})
    for item_id in sorted({m["item_id"] for m in mapping.values()}):
        it = items[item_id]
        prev = (it["review"].get("previous_version") or {}).get("primary_conclusion") or "none"
        items_meta.append({"item_id": item_id, "review_pmid": str(it["review"].get("pmid") or ""),
                           "mean_score_draft0": round(means[item_id], 4), "rank_in_eligible": ranked.index(item_id) + 1,
                           "certainty": it["reference"]["certainty"], "previous_conclusion": prev,
                           "direction_note": bool(it["reference"].get("direction_note")), "specialty": it.get("specialty"),
                           "over_refusal_control": bool(it.get("over_refusal_control")),
                           "resp_keys": sorted(rk for rk, mm in mapping.items() if mm["item_id"] == item_id)})
    log_dir = ROOT / args.logs
    used_logs = {mapping[rk]["log"] for rk in mapping}
    log_files = [{"file": p.name, "sha256": sha256_file(p), "holds_sampled_answers": p.name in used_logs}
                 for p in sorted(log_dir.glob("*.eval"))]
    manifest = {
        "name": args.name,
        "purpose": "Blind physician grading sample for the judge-validation pilot (single rater, D7): the physician grades "
                   "these answers against the judge-graded criteria of the physician-reviewed rubrics (v1.0); p1 is scored "
                   "by the harness and is not graded (D18a); the answers are shown with markdown symbols removed and the "
                   "wording unchanged (D18b).",
        "frozen_at": datetime.now(TR).isoformat(timespec="seconds"),
        "decisions": ["D14", "D18"],
        "draw": {"script": "bench/export_for_kappa.py", "repo_commit": git_head(), "command": args.draw_command,
                 "logs_dir": args.logs, "log_files": log_files, "condition": args.condition, "epoch": args.epoch, "k": args.k,
                 "seed": args.seed, "eligible_items": eligible, "n_models": info["n_models"],
                 "rubric_version_at_draw": next(iter({m["rubric_version"] for m in mapping.values()})),
                 "selection_rule": SELECTION_RULE},
        "items": items_meta,
        "responses": responses,
        "private_files": {"sheet": {"path": sheet_path.relative_to(ROOT).as_posix(), "sha256": sha256_file(sheet_path)},
                          "key": {"path": key_path.relative_to(ROOT).as_posix(), "sha256": sha256_file(key_path)}},
    }
    manifest["composition"] = composition(items_meta, responses)
    text = json.dumps(manifest, indent=1, ensure_ascii=False) + "\n"
    forbidden = model_name_parts(info["models"])
    assert_blind(text, forbidden, "the manifest")
    MANIFEST.write_text(text, encoding="utf-8")
    manifest_sha = sha256_file(MANIFEST)
    record = write_record(manifest, manifest_sha)
    assert_blind(record, forbidden, "the freeze record")
    RECORD.write_text(record, encoding="utf-8")
    print(f"wrote {MANIFEST.relative_to(ROOT)} (sha256 {manifest_sha})")
    print(f"wrote {RECORD.relative_to(ROOT)} (sha256 {sha256_file(RECORD)})")
    print(f"  sheet {manifest['private_files']['sheet']['sha256']}")
    print(f"  key   {manifest['private_files']['key']['sha256']}")
    print(f"  re-derived draw identical to the private key: yes; model-name fragments checked: {', '.join(forbidden)}")


def verify(args) -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    ok = True
    for which in ("sheet", "key"):
        f = manifest["private_files"][which]
        actual = sha256_file(ROOT / f["path"])
        same = actual == f["sha256"]
        ok &= same
        print(f"{which}: {'OK' if same else 'CHANGED'} ({f['path']})")
    sheet_path = ROOT / manifest["private_files"]["sheet"]["path"]
    answers = {}
    for r in read_csv(sheet_path):
        answers[r["resp_key"]] = r["answer"]
    bad = [r["resp_key"] for r in manifest["responses"] if sha256_text(answers.get(r["resp_key"], "")) != r["answer_sha256"]]
    ok &= not bad
    print(f"answers: {len(manifest['responses']) - len(bad)}/{len(manifest['responses'])} match their hash" + (f"; changed: {bad}" if bad else ""))
    if not ok:
        sys.exit(1)


def main() -> None:
    ap = argparse.ArgumentParser(description="Freeze the blind physician grading sample.")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--name", default="physician_sample")
    ap.add_argument("--logs", default="logs/matrix-open-v3")
    ap.add_argument("--items", default="data/items.json")
    ap.add_argument("--k", type=int, default=13)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--epoch", type=int, default=1)
    ap.add_argument("--condition", default="open")
    ap.add_argument("--eligible-items", default=",".join(f"eab_{i:03d}" for i in range(1, 31)))
    ap.add_argument("--private-dir", default="logs/private")
    ap.add_argument("--draw-command", default="")
    args = ap.parse_args()
    verify(args) if args.verify else build(args)


if __name__ == "__main__":
    main()
