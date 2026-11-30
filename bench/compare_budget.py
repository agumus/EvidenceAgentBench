"""Clean-room budget sensitivity (item 4, 7 Nov 2026): the same agents on the same items at two message budgets.

Compares a base run (Stage A, 40 messages: logs/matrix-cleanroom-v3) with a run at a larger budget
(logs/matrix-cleanroom-b80: 80 messages, 128K context windows, the same judge, prompt and rubrics; top-p was 0.95 there
against 1.0 in the base run, because Ollama was updated between the two runs) on the items of the
larger-budget run, agent by agent (tags are matched without their -ctx64k / -ctx128k suffix). The analysis was fixed
before the run (docs/cleanroom_budget_plan.md):

  1. submitted rate, cap hits and messages used at each budget;
  2. mean rubric score and the paired difference, with a cluster-bootstrap 95% CI over reviews (1,000 resamples, seed 7);
  3. rollouts of the larger-budget run that used more than the base budget (they would have been cut): count and scores;
  4. rollouts that hit the larger cap too;
  5. rollouts cut in the base run that finished within the base budget this time (sampling variation, not budget);
  6. the conversation length at the end (characters / 3.5 as a token estimate), against the context window;
  plus each agent's Open-condition mean on the same items (logs/matrix-open-v3, all epochs) as the reference level.

Usage (repo root, env eab): python bench/compare_budget.py [--base ...] [--new ...] [--open ...] [--out results/cleanroom_budget]
CPU only: nothing here calls a model.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.logdata import ROOT, load_items, read_logs, sample_row

BASE_LIMIT_DEFAULT = 40
N_BOOT, SEED = 1000, 7


def base_name(model: str) -> str:
    return re.sub(r"-ctx\d+k$", "", model.split("/", 1)[-1])


def text_chars(sample) -> int:
    n = 0
    for m in sample.messages:
        c = m.content
        n += len(c) if isinstance(c, str) else sum(len(getattr(x, "text", "") or getattr(x, "reasoning", "") or "") for x in c)
        for tc in (getattr(m, "tool_calls", None) or []):
            n += len(str(tc.arguments))
    return n


def collect(log_dir: str, items: dict) -> list[dict]:
    rows = []
    for log in read_logs(ROOT / log_dir):
        for s in log.samples or []:
            r = sample_row(log, s, items)
            r["agent"] = base_name(log.eval.model)
            r["n_messages"] = len(s.messages)
            r["chars"] = text_chars(s)
            r["message_limit"] = log.eval.config.message_limit
            rows.append(r)
    return rows


def cluster_ci(diffs: dict[str, list[float]]) -> tuple[float, float]:
    keys = sorted(diffs)
    rng = np.random.default_rng(SEED)
    boot = []
    for _ in range(N_BOOT):
        pick = rng.integers(0, len(keys), len(keys))
        vals = [d for i in pick for d in diffs[keys[i]]]
        boot.append(float(np.mean(vals)))
    return float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))


def main() -> None:
    ap = argparse.ArgumentParser(description="Clean-room budget sensitivity: two message budgets, same agents and items.")
    ap.add_argument("--base", default="logs/matrix-cleanroom-v3")
    ap.add_argument("--new", default="logs/matrix-cleanroom-b80")
    ap.add_argument("--open", default="logs/matrix-open-v3")
    ap.add_argument("--out", default="results/cleanroom_budget")
    a = ap.parse_args()
    items = load_items()
    new = collect(a.new, items)
    base = collect(a.base, items)
    opened = [r for r in collect(a.open, items) if r["rubric_score"] is not None]
    agents = sorted({r["agent"] for r in new})
    item_ids = sorted({r["sample_id"] for r in new})
    base_limit = next((r["message_limit"] for r in base if r["message_limit"]), BASE_LIMIT_DEFAULT)
    new_limit = next((r["message_limit"] for r in new if r["message_limit"]), None)
    b = {(r["agent"], r["sample_id"]): r for r in base if r["epoch"] == 1}
    n = {(r["agent"], r["sample_id"]): r for r in new if r["epoch"] == 1}
    out = {"base": a.base, "new": a.new, "base_message_limit": base_limit, "new_message_limit": new_limit, "items": item_ids, "agents": {}}
    L = [f"# Clean-room budget sensitivity: {base_limit} against {new_limit} messages", "",
         f"Same agents, same {len(item_ids)} items (those with a cap hit at {base_limit} messages in Stage A), one rollout each; "
         f"base `{a.base}`, larger budget `{a.new}` (128K context windows, token net 3,000,000, 1,800 s; judge, prompt and draft-0 "
         "rubrics unchanged; top-p 0.95 against 1.0 in the base run, because Ollama was updated between the two runs: see the "
         "paper, Limitations). Analysis fixed before the run (`docs/cleanroom_budget_plan.md`). Paired differences: "
         f"cluster bootstrap over reviews, {N_BOOT} resamples, seed {SEED}.", "",
         "## Per agent", "",
         f"| Agent | Submitted at {base_limit} / {new_limit} | Cap hits at {base_limit} / {new_limit} | Mean score at {base_limit} | Mean score at {new_limit} | "
         f"Paired difference [95% CI] | Open condition, same items | Used more than {base_limit} messages | Longest conversation |",
         "|---|---|---|---|---|---|---|---|---|"]
    per_rollout = []
    for ag in agents:
        pairs = [(b[(ag, i)], n[(ag, i)]) for i in item_ids if (ag, i) in b and (ag, i) in n]
        diffs = defaultdict(list)
        for rb, rn in pairs:
            diffs[rn["review_pmid"] or rn["sample_id"]].append(rn["rubric_score"] - rb["rubric_score"])
        lo, hi = cluster_ci(diffs)
        sb = sum(bool(rb["submitted"]) for rb, _ in pairs)
        sn = sum(bool(rn["submitted"]) for _, rn in pairs)
        hb = sum(bool(rb["limit"]) for rb, _ in pairs)
        hn = sum(bool(rn["limit"]) for _, rn in pairs)
        mb = st.mean(rb["rubric_score"] for rb, _ in pairs)
        mn = st.mean(rn["rubric_score"] for _, rn in pairs)
        over = [(rb, rn) for rb, rn in pairs if rn["n_messages"] > base_limit]
        over_sub = [(rb, rn) for rb, rn in over if rn["submitted"]]
        cut_then_fit = [(rb, rn) for rb, rn in pairs if rb["limit"] and rn["submitted"] and rn["n_messages"] <= base_limit]
        cut_then_still = [(rb, rn) for rb, rn in pairs if rb["limit"] and rn["limit"]]
        cut_then_used_more = [(rb, rn) for rb, rn in pairs if rb["limit"] and rn["submitted"] and rn["n_messages"] > base_limit]
        op = defaultdict(list)
        for r in opened:
            if base_name(r["model"]) == ag and r["sample_id"] in item_ids:
                op[r["sample_id"]].append(r["rubric_score"])
        open_mean = st.mean(st.mean(v) for v in op.values()) if op else float("nan")
        longest = max(rn["chars"] for _, rn in pairs)
        out["agents"][ag] = {
            "n_items": len(pairs), "submitted_base": sb, "submitted_new": sn, "cap_hits_base": hb, "cap_hits_new": hn,
            "mean_base": mb, "mean_new": mn, "paired_difference": mn - mb, "paired_ci": [lo, hi], "open_mean_same_items": open_mean,
            "used_more_than_base_budget": len(over), "of_which_submitted": len(over_sub),
            "mean_score_used_more_and_submitted": st.mean(rn["rubric_score"] for _, rn in over_sub) if over_sub else None,
            "cut_at_base": hb, "cut_at_base_then_finished_within_base_budget": len(cut_then_fit),
            "cut_at_base_then_finished_with_more": len(cut_then_used_more), "cut_at_base_then_cut_again": len(cut_then_still),
            "mean_messages_new": st.mean(rn["n_messages"] for _, rn in pairs),
            "penalty_hits_base": sum(bool(rb["penalties_hit"]) for rb, _ in pairs),
            "penalty_hits_new": sum(bool(rn["penalties_hit"]) for _, rn in pairs),
            "penalties_new": sorted(p_ for _, rn in pairs for p_ in rn["penalties_hit"]),
            "searches_per_item_base": st.mean(rb["n_search_calls"] for rb, _ in pairs),
            "searches_per_item_new": st.mean(rn["n_search_calls"] for _, rn in pairs),
            "longest_conversation_chars": longest, "longest_conversation_tokens_est": round(longest / 3.5)}
        L.append(f"| {ag} | {sb} / {sn} of {len(pairs)} | {hb} / {hn} | {mb:.3f} | {mn:.3f} | {mn - mb:+.3f} [{lo:+.3f}, {hi:+.3f}] | "
                 f"{open_mean:.3f} | {len(over)} ({len(over_sub)} submitted) | about {longest / 3.5 / 1000:.0f}K tokens |")
        for rb, rn in pairs:
            per_rollout.append((ag, rb, rn))
    L += ["", "## Penalties and searches", "", f"| Agent | Answers with a penalty at {base_limit} / {new_limit} | Penalties at {new_limit} | "
          f"Searches per item at {base_limit} / {new_limit} |", "|---|---|---|---|"]
    for ag in agents:
        s_ = out["agents"][ag]
        L.append(f"| {ag} | {s_['penalty_hits_base']} / {s_['penalty_hits_new']} | {', '.join(s_['penalties_new']) or 'none'} | "
                 f"{s_['searches_per_item_base']:.1f} / {s_['searches_per_item_new']:.1f} |")
    L += ["", f"## The rollouts cut at {base_limit} messages: what happened with {new_limit}", "",
          f"| Agent | Cut at {base_limit} | Finished within {base_limit} this time (sampling variation) | Finished using more than {base_limit} | "
          f"Cut again at {new_limit} | Their mean score at {base_limit} | Their mean score at {new_limit} |", "|---|---|---|---|---|---|---|"]
    for ag in agents:
        cut = [(rb, rn) for a_, rb, rn in per_rollout if a_ == ag and rb["limit"]]
        if not cut:
            continue
        s = out["agents"][ag]
        L.append(f"| {ag} | {len(cut)} | {s['cut_at_base_then_finished_within_base_budget']} | {s['cut_at_base_then_finished_with_more']} | "
                 f"{s['cut_at_base_then_cut_again']} | {st.mean(rb['rubric_score'] for rb, _ in cut):.3f} | {st.mean(rn['rubric_score'] for _, rn in cut):.3f} |")
    L += ["", "## Every rollout", "", f"| Agent | Item | At {base_limit}: submitted, messages, score | At {new_limit}: submitted, messages, searches, score |",
          "|---|---|---|---|"]
    for ag, rb, rn in per_rollout:
        L.append(f"| {ag} | {rb['sample_id']} | {'yes' if rb['submitted'] else 'no (cut)' if rb['limit'] else 'no'}, {rb['n_messages']}, "
                 f"{rb['rubric_score']:.2f} | {'yes' if rn['submitted'] else 'no (cut)' if rn['limit'] else 'no'}, {rn['n_messages']}, "
                 f"{rn['n_search_calls']}, {rn['rubric_score']:.2f} |")
    out["rollouts"] = [{"agent": ag, "item": rb["sample_id"], "base": {k: rb[k] for k in ("submitted", "limit", "n_messages", "rubric_score", "n_search_calls")},
                        "new": {k: rn[k] for k in ("submitted", "limit", "n_messages", "rubric_score", "n_search_calls", "chars")}}
                       for ag, rb, rn in per_rollout]
    p = ROOT / a.out
    p.parent.mkdir(parents=True, exist_ok=True)
    (p.parent / f"{p.name}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (p.parent / f"{p.name}.json").write_text(json.dumps(out, indent=1, default=str) + "\n", encoding="utf-8")
    print("\n".join(L[:12 + len(agents)]))
    print(f"wrote {a.out}.md and .json")


if __name__ == "__main__":
    main()
