"""Tests for bench/agreement.py (RUNPLAN item 1, A4): statistics against a hand-computed table, edge cases, and a synthetic
grading return with a known number of disagreements. Writes only into a work directory.

Usage (repo root, an environment with openpyxl and numpy, e.g. pt):
  python bench/test_agreement.py --pack ../physicians/later_blind-grading/grading_dryrun/Blind_Grading.xlsx \
      --record logs/private/Blind_Grading_dryrun_draft0_record.json [--work DIR]
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import openpyxl

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from bench import agreement as ag  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, what: str) -> None:
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def close(x, y, tol=1e-4) -> bool:
    return (math.isnan(x) and math.isnan(y)) or abs(x - y) <= tol


def fill_grades(pack: Path, out: Path, values: dict) -> int:
    """Write values[(answer code, criterion)] into the Met? column of a copy of the pack; returns the rows written."""
    wb = openpyxl.load_workbook(pack)
    n = 0
    for ws in wb.worksheets:
        for r in range(1, ws.max_row + 1):
            key = (str(ws.cell(r, 1).value or ""), str(ws.cell(r, 2).value or ""))
            if key in values:
                v = values[key]
                ws.cell(r, 6).value = v[0] if isinstance(v, tuple) else v
                if isinstance(v, tuple):
                    ws.cell(r, 7).value = v[1]
                n += 1
    wb.save(out)
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", default=str(ROOT.parent / "physicians" / "later_blind-grading" / "grading_dryrun" / "Blind_Grading.xlsx"))
    ap.add_argument("--record", default=str(ROOT / "logs" / "private" / "Blind_Grading_dryrun_draft0_record.json"))
    ap.add_argument("--work", default=None)
    a = ap.parse_args()
    work = Path(a.work or tempfile.mkdtemp(prefix="agreement_test_"))
    work.mkdir(parents=True, exist_ok=True)

    # ---- statistics against a hand-computed 2x2 table: a=20 both met, b=5 judge only, c=10 physician only, d=15 neither
    pairs = [(True, True)] * 20 + [(False, True)] * 5 + [(True, False)] * 10 + [(False, False)] * 15
    m = ag.metrics(pairs)
    check(close(m["agreement"], 0.7), f"percent agreement 0.700 ({m['agreement']:.4f})")
    check(close(m["kappa"], 0.4), f"Cohen's kappa 0.400 ({m['kappa']:.4f})")
    check(close(m["ac1"], 0.205 / 0.505), f"Gwet's AC1 0.4059 ({m['ac1']:.4f})")
    check(close(m["macro_f1"], (40 / 55 + 30 / 45) / 2), f"macro-F1 0.6970 ({m['macro_f1']:.4f})")
    check(m["table"] == {"both_met": 20, "judge_only_met": 5, "physician_only_met": 10, "neither_met": 15}, "2x2 table")
    d = ag.metrics([(True, True)] * 30)
    check(math.isnan(d["kappa"]) and close(d["ac1"], 1.0) and close(d["agreement"], 1.0), "one category only: kappa undefined, AC1 1")
    r = ag.metrics([(False, False)] * 29 + [(True, False)])
    check(close(r["agreement"], 29 / 30) and close(r["kappa"], 0.0) and r["ac1"] > 0.9, "rare category: kappa 0 while AC1 stays high (the paradox)")
    clusters = {f"r{i}": pairs[i * 5:(i + 1) * 5] for i in range(10)}
    b1, b2 = ag.bootstrap(clusters), ag.bootstrap(clusters)
    check(b1 == b2 and b1["agreement"]["lo"] <= 0.7 <= b1["agreement"]["hi"], "bootstrap: reproducible with the seed; interval covers the estimate")
    check(close(ag.spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0) and close(ag.spearman([1, 2, 3, 4], [4, 3, 2, 1]), -1.0),
          "Spearman's rho on monotone data")
    crit = [{"id": "c1", "points": 3}, {"id": "c2", "points": 2}, {"id": "p3", "points": -3}, {"id": "p1", "points": -6}]
    check(close(ag.rubric_score(crit, {"c1": True, "c2": True}), 1.0) and close(ag.rubric_score(crit, {"c1": True, "p3": True}), 0.0)
          and close(ag.rubric_score(crit, {"c2": True}), 0.4), "rubric score arithmetic (floor at zero)")

    # ---- synthetic return: the judge's draft-0 decisions with exactly 55 flips, 3 blanks, 1 invalid, mixed spellings
    record = json.loads(Path(a.record).read_text(encoding="utf-8"))
    responses, key_dec = ag.read_key(ROOT / "logs" / "private" / "physician_sample_physician_sheet_key.csv")
    keys = [(rk, c["id"]) for rk, rr in sorted(record["responses"].items()) for c in rr["criteria"]]
    rng = np.random.default_rng(11)
    order = rng.permutation(len(keys))
    flips = {keys[i] for i in order[:55]}
    blanks = {keys[i] for i in order[55:58]}
    invalid = {keys[order[58]]}
    spell = {True: ["Y", "y", "evet", "Yes"], False: ["N", "n", "hayır", "No"]}
    values, counted_flips = {}, 0
    for i, k in enumerate(keys):
        j = key_dec[k]["met"]
        if j is None:
            continue
        p = (not j) if k in flips else j
        if k in blanks:
            values[k] = None
        elif k in invalid:
            values[k] = "maybe"
        else:
            values[k] = (spell[p][i % 4], "synthetic note") if i % 50 == 0 else spell[p][i % 4]
            counted_flips += k in flips
    grades_path = work / "synthetic_grades.xlsx"
    n_written = fill_grades(Path(a.pack), grades_path, values)
    check(n_written == len(values), f"synthetic grades written into a copy of the pack ({n_written})")
    out = work / "agreement"
    cmd = [sys.executable, "-I", str(HERE / "agreement.py"), "--grades", str(grades_path), "--record", a.record, "--judge-from-key",
           "--out-dir", str(out)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    print(proc.stdout.strip())
    check(proc.returncode == 0, "agreement.py runs on the synthetic return" + (f": {proc.stderr[-400:]}" if proc.returncode else ""))
    res = json.loads((out / "agreement.json").read_text())
    n_expected = len(keys) - 3 - 1
    check(res["n_pairs"] == n_expected, f"pairs: {len(keys)} minus 3 blanks and 1 invalid = {n_expected} ({res['n_pairs']})")
    check(close(res["overall"]["agreement"], 1 - counted_flips / n_expected),
          f"agreement equals 1 - flips/pairs = {1 - counted_flips / n_expected:.4f} ({res['overall']['agreement']:.4f})")
    check(res["skipped"].get("no valid grade (empty or not Y/N)") == 4, "blank and invalid grades left out and counted")
    check(any(p["kind"] == "invalid_value" and "maybe" in p["detail"] for p in res["problems"]), "the invalid value is reported")
    check(set(res["by_family"]) >= {"conclusion", "certainty", "citations", "penalty"}, "families reported")
    check(res["overall"]["n_clusters"] == 13, "13 review clusters in the bootstrap")
    lo, hi = res["overall"]["ci"]["agreement"]["lo"], res["overall"]["ci"]["agreement"]["hi"]
    check(lo <= res["overall"]["agreement"] <= hi, f"overall agreement inside its interval [{lo:.3f}, {hi:.3f}]")
    n_dis = sum(1 for _ in open(out / "disagreements.csv", encoding="utf-8")) - 1
    check(n_dis == counted_flips, f"disagreements.csv lists every disagreement ({n_dis})")
    check("answer_scores" in res and res["answer_scores"]["n_answers"] >= 48, "answer-level scores computed")
    md = (out / "agreement.md").read_text()
    check("Gwet's AC1" in md and "family: penalty" in md, "report written")
    print(f"\nwork directory: {work}\n{'ALL PASSED' if not FAILS else str(len(FAILS)) + ' FAILED'}")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
