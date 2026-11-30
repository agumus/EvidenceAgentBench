"""Export judge decisions for the agreement analysis and draw the blind physician sheet (Part 3.5.4, 3.7; D12).

Usage (repo root):
  python bench/export_for_kappa.py --logs logs/pilot --out results/pilot --decisions
  python bench/export_for_kappa.py --logs logs/pilot --out results/pilot --physician-sheet [--k 10] [--seed 7] [--epoch 1]
      [--condition open] [--eligible-items eab_001,eab_005 | path/to/ids.txt] [--private-dir logs/private]

--decisions writes <out>_decisions.csv: one row per sample x epoch x active criterion with the judge's decision
(item_id, model, epoch, criterion_id, family, points, met, explanation, judge, judge_prompt_version, scorer_version,
rubric_version, graded_by). graded_by is "harness" for p1 since rubric_scorer_v2 (the harness compares cited and
retrieved identifiers) and "judge" otherwise; the agreement analysis treats them as two raters.

--physician-sheet draws the validation sample decided on 20 Oct 2026 (D12): K items (default 10) times every model in
the logs, epoch 1, Open condition, the items quantile-spaced by their mean rubric score across the models so that the
sample spans the quality range. It writes two files into a git-ignored private directory (default logs/private/):
  <name>_physician_sheet.csv       blind: resp_key, question, answer, retrieved_ids, criterion_id, criterion, points,
                                   phys_met (empty, Y/N for the physician), note (empty). Responses are shuffled with
                                   the seed and the criteria of one response stay together in rubric order (grading guide
                                   B2: read the answer once, then judge every criterion).
  <name>_physician_sheet_key.csv   private: resp_key to model, item, epoch, log, rubric score, and the judge's decision
                                   per criterion (join with the returned sheet on resp_key and criterion_id).
Only active criteria appear (inactive c8 placeholders are not in the score). Part 3.5.4 restricts the eligible items to
the ones the physician reviewed (rubric_changelog.md); pass them with --eligible-items once they exist; the default is
every item in the logs (the MVP has no physician-reviewed rubric yet).
CPU only: nothing here calls a model.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.logdata import ROOT, format_identifier, load_items, read_logs, rows_from_logs

DECISION_COLS = ["item_id", "model", "epoch", "criterion_id", "family", "points", "met", "explanation", "judge",
                 "judge_prompt_version", "scorer_version", "rubric_version", "graded_by"]
SHEET_COLS = ["resp_key", "question", "answer", "retrieved_ids", "criterion_id", "criterion", "points", "phys_met", "note"]
KEY_COLS = ["resp_key", "model", "item_id", "review_pmid", "epoch", "log", "rubric_score", "criterion_id", "family", "points", "judge_met",
            "graded_by", "judge_explanation", "judge", "judge_prompt_version", "scorer_version", "rubric_version"]


def graded_by(decision: dict) -> str:
    return "harness" if decision.get("raw") == "harness" or decision.get("attempts") == 0 else "judge"


def met_str(met) -> str:
    return "" if met is None else ("Y" if met else "N")


def write_csv(path: Path, cols: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def decisions_table(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        for d in r["criteria"]:
            out.append({"item_id": r["sample_id"], "model": r["model"], "epoch": r["epoch"], "criterion_id": d["id"],
                        "family": d.get("family"), "points": d.get("points"), "met": met_str(d.get("met")),
                        "explanation": d.get("explanation"), "judge": r["judge"], "judge_prompt_version": r["judge_prompt_version"],
                        "scorer_version": r["scorer_version"] or "", "rubric_version": r["rubric_version"], "graded_by": graded_by(d)})
    return out


def parse_eligible(spec: str | None) -> set[str] | None:
    if not spec:
        return None
    p = Path(spec)
    if p.exists():
        text = p.read_text(encoding="utf-8")
        return {t.strip().strip('",[]') for t in text.replace("\n", ",").split(",") if t.strip().strip('",[]')}
    return {t.strip() for t in spec.split(",") if t.strip()}


def draw_sheet(rows: list[dict], k: int, seed: int, epoch: int, condition: str, eligible: set[str] | None) -> tuple[list[dict], list[dict], dict]:
    pool = [r for r in rows if r["epoch"] == epoch and (r["condition"] or "open") == condition and r["rubric_score"] is not None]
    models = sorted({r["model"] for r in pool})
    by_item: dict[str, dict[str, dict]] = defaultdict(dict)
    for r in pool:
        by_item[r["sample_id"]][r["model"]] = r
    complete = {i: v for i, v in by_item.items() if set(v) == set(models)}
    dropped_incomplete = sorted(set(by_item) - set(complete))
    if eligible is not None:
        dropped_ineligible = sorted(set(complete) - eligible)
        complete = {i: v for i, v in complete.items() if i in eligible}
    else:
        dropped_ineligible = []
    if not complete:
        sys.exit("no item has a scored epoch-%d %s response from every model" % (epoch, condition))
    means = {i: float(np.mean([v[m]["rubric_score"] for m in models])) for i, v in complete.items()}
    ordered = sorted(means, key=lambda i: (means[i], i))                    # ascending mean score, ties by id
    if k >= len(ordered):
        picked_items = ordered
    else:
        idx = np.unique(np.linspace(0, len(ordered) - 1, k).round().astype(int))
        picked_items = [ordered[i] for i in idx]
    responses = [complete[i][m] for i in picked_items for m in models]
    rng = np.random.default_rng(seed)
    perm = rng.permutation(len(responses))
    width = len(str(len(responses)))
    keyed = sorted(zip(perm, responses), key=lambda t: t[0])
    sheet, key = [], []
    for rank, (_, r) in enumerate(keyed, 1):
        resp_key = f"R{rank:0{width}d}"
        retrieved = ", ".join(format_identifier(t) for t in r["retrieved"]) or "none"
        for d in r["criteria"]:
            sheet.append({"resp_key": resp_key, "question": r["question"], "answer": r["answer"], "retrieved_ids": retrieved,
                          "criterion_id": d["id"], "criterion": d["criterion"], "points": d["points"], "phys_met": "", "note": ""})
            key.append({"resp_key": resp_key, "model": r["model"], "item_id": r["sample_id"], "review_pmid": r.get("review_pmid") or "",  # cluster for the agreement CIs (T4.3a)
                        "epoch": r["epoch"], "log": r["log"],
                        "rubric_score": r["rubric_score"], "criterion_id": d["id"], "family": d.get("family"), "points": d["points"],
                        "judge_met": met_str(d.get("met")), "graded_by": graded_by(d), "judge_explanation": d.get("explanation"),
                        "judge": r["judge"], "judge_prompt_version": r["judge_prompt_version"], "scorer_version": r["scorer_version"] or "",
                        "rubric_version": r["rubric_version"]})
    info = {"models": models, "n_models": len(models), "k_requested": k, "items_picked": picked_items, "item_means": {i: means[i] for i in picked_items},
            "n_responses": len(responses), "n_criterion_rows": len(sheet), "n_judge_rows": sum(1 for s in key if s["graded_by"] == "judge"),
            "dropped_incomplete": dropped_incomplete, "dropped_ineligible": dropped_ineligible, "epoch": epoch, "condition": condition, "seed": seed}
    return sheet, key, info


def main() -> None:
    ap = argparse.ArgumentParser(description="Export judge decisions and draw the blind physician sheet.")
    ap.add_argument("--logs", required=True)
    ap.add_argument("--out", required=True, help="output prefix for the decisions file, e.g. results/pilot")
    ap.add_argument("--items", default="data/items.json")
    ap.add_argument("--decisions", action="store_true")
    ap.add_argument("--physician-sheet", action="store_true")
    ap.add_argument("--k", type=int, default=10, help="items in the physician sample (times every model)")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--epoch", type=int, default=1)
    ap.add_argument("--condition", default="open")
    ap.add_argument("--eligible-items", default=None, help="comma-separated item ids or a file with them (physician-reviewed items)")
    ap.add_argument("--private-dir", default="logs/private", help="git-ignored directory for the sheet and its key")
    ap.add_argument("--include-incomplete", action="store_true")
    args = ap.parse_args()
    if not (args.decisions or args.physician_sheet):
        ap.error("choose --decisions and/or --physician-sheet")
    items = load_items(args.items)
    rows = rows_from_logs(read_logs(args.logs, include_incomplete=args.include_incomplete), items)
    out = Path(args.out)
    name = out.name
    if args.decisions:
        table = decisions_table(rows)
        path = out.parent / f"{name}_decisions.csv"
        write_csv(path, DECISION_COLS, table)
        n_h = sum(1 for t in table if t["graded_by"] == "harness")
        print(f"wrote {path}: {len(table)} criterion decisions from {len(rows)} samples ({len(table) - n_h} by the judge, {n_h} by the harness)")
    if args.physician_sheet:
        private = Path(args.private_dir) if Path(args.private_dir).is_absolute() else ROOT / args.private_dir
        ignored = _git_ignored(private)
        sheet, key, info = draw_sheet(rows, args.k, args.seed, args.epoch, args.condition, parse_eligible(args.eligible_items))
        sheet_path, key_path = private / f"{name}_physician_sheet.csv", private / f"{name}_physician_sheet_key.csv"
        write_csv(sheet_path, SHEET_COLS, sheet)
        write_csv(key_path, KEY_COLS, key)
        print(f"wrote {sheet_path} ({info['n_responses']} responses, {info['n_criterion_rows']} criterion rows, {info['n_judge_rows']} judged by the judge)")
        print(f"wrote {key_path} (PRIVATE: maps resp_key to model and item; directory git-ignored: {ignored})")
        print(f"  {len(info['items_picked'])} items x {info['n_models']} models, epoch {info['epoch']}, condition {info['condition']}, seed {info['seed']}")
        print("  items (mean score across models): " + ", ".join(f"{i} ({info['item_means'][i]:.2f})" for i in info["items_picked"]))
        if info["dropped_incomplete"]:
            print(f"  items without a response from every model (not eligible): {', '.join(info['dropped_incomplete'])}")
        if info["dropped_ineligible"]:
            print(f"  items outside --eligible-items: {len(info['dropped_ineligible'])}")


def _git_ignored(path: Path) -> str:
    """Says whether the directory is covered by a .gitignore line (a plain check of the repo's .gitignore)."""
    gi = ROOT / ".gitignore"
    if not gi.exists():
        return "no .gitignore found"
    rel = path.resolve().relative_to(ROOT.resolve()).as_posix() if path.resolve().is_relative_to(ROOT.resolve()) else None
    if rel is None:
        return "outside the repo"
    patterns = [l.strip().rstrip("/") for l in gi.read_text().splitlines() if l.strip() and not l.startswith("#")]
    hit = [p for p in patterns if rel == p or rel.startswith(p + "/")]
    return f"yes, by '{hit[0]}/'" if hit else "NO: add it to .gitignore before committing"


if __name__ == "__main__":
    main()
