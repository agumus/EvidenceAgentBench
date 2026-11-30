"""Synthetic checks for bench/judge_panel.py (pt environment): exclusions, pairwise agreement, Fleiss' kappa, per-agent scores.

Usage (repo root, the pt environment): python bench/test_judge_panel.py   (ends with ALL PASSED)
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bench.judge_panel import fleiss  # noqa: E402

CRIT = [("c1", 5, "certainty"), ("c2", 3, "conclusion"), ("p2", -3, "penalty")]
REC = "ollama/gemma4:31b-mlx-ctx64k"
AGENT_A, NEMO = "ollama/agent-a:1b-ctx64k", "ollama/nemotron-3.5-super:120b-ctx64k"


def rows(judge: str, flip: set, flip_own: bool = False) -> list[dict]:
    out = []
    for log, model in (("a.eval", AGENT_A), ("n.eval", NEMO)):
        for item in ("eab_901", "eab_902", "eab_903", "eab_904"):
            for cid, pts, fam in CRIT + [("p1", -5, "penalty")]:
                rec = (cid == "c1") or (cid == "c2" and item in ("eab_901", "eab_903"))
                key = (log, item, cid)
                met = (not rec) if (key in flip or (flip_own and model == judge)) else rec
                out.append({"log": log, "model": model, "task": "evidence_open", "sample_id": item, "epoch": 1, "criterion_id": cid,
                            "criterion": cid, "points": pts, "family": fam, "met": met, "judge": judge,
                            "original_met": rec, "original_judge": REC})
    return out


def main() -> None:
    assert abs(fleiss([[True, True], [True, False], [False, False], [False, True], [True, True]]) - (0.6 - 0.52) / 0.48) < 1e-12
    assert fleiss([[True, True, True], [False, False, False], [True, True, True]]) == 1.0
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        lag = t / "laguna.jsonl"
        lag.write_text("\n".join(json.dumps(r) for r in rows("ollama/laguna-x:1b-ctx64k", {("a.eval", "eab_902", "c2"), ("n.eval", "eab_904", "p2")})))
        nem = t / "nemotron.jsonl"
        nem.write_text("\n".join(json.dumps(r) for r in rows(NEMO, set(), flip_own=True)))
        un = t / "unanswered.json"
        un.write_text(json.dumps([["a.eval", "eab_904", 1]]))
        out = t / "panel"
        subprocess.run([sys.executable, "-I", str(ROOT / "bench" / "judge_panel.py"), "--decisions", str(lag), str(nem),
                        "--unanswered", str(un), "--out", str(out)], check=True, capture_output=True)
        res = json.loads(out.with_suffix(".json").read_text())
    rec, lagn, nemn = "gemma4:31b-mlx", "laguna-x:1b", "nemotron-3.5-super:120b"
    assert res["raters"] == [rec, lagn, nemn], res["raters"]
    # 2 logs x 4 items x 3 judged criteria = 24 decisions; one answer of a.eval dropped as unanswered: 21
    assert res["per_rater"][rec]["decisions"] == 21 and res["per_rater"][lagn]["decisions"] == 21
    assert res["own_answer_decisions_dropped"] == {nemn: 12}, res["own_answer_decisions_dropped"]
    assert res["per_rater"][nemn]["decisions"] == 9
    p = res["pairs"][f"{rec} | {lagn}"]
    assert p["n"] == 21 and abs(p["agreement"] - 19 / 21) < 1e-12, p
    q = res["pairs"][f"{rec} | {nemn}"]
    assert q["n"] == 9 and q["agreement"] == 1.0, q
    assert res["panel"]["n"] == 9 and res["panel"]["raters"] == 3
    assert abs(res["panel"]["unanimous"] - 8 / 9) < 1e-12        # the laguna flip on a.eval eab_902 c2 is in the complete set
    ba = res["by_agent"]
    assert ba[nemn]["own"] == [nemn] and nemn not in ba[nemn] and ba[nemn]["answers"] == 4
    assert ba["agent-a:1b"]["answers"] == 3 and ba["agent-a:1b"][rec] == ba["agent-a:1b"][nemn]
    # agent-a, record: eab_901 (5+3)/8 = 1, eab_902 5/8, eab_903 1  -> mean (1 + 0.625 + 1)/3; laguna flips eab_902 c2 to met -> 1
    assert abs(ba["agent-a:1b"][rec] - (2.625 / 3)) < 1e-12 and abs(ba["agent-a:1b"][lagn] - 1.0) < 1e-12
    assert not math.isnan(res["panel"]["fleiss_kappa"])
    print("ALL PASSED")


if __name__ == "__main__":
    main()
