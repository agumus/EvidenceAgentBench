"""Print what happened in an EvidenceAgentBench eval log: scores, criterion decisions, tool calls, identifiers, tokens, time.

Usage (repo root):
  python bench/summarize_log.py logs/dev                 # newest .eval in the directory
  python bench/summarize_log.py logs/dev/<file>.eval --verbose   # also the judge's explanation per criterion
  python bench/summarize_log.py logs/dev --json          # one JSON object per sample on stdout
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:      # run as `python bench/summarize_log.py`
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from inspect_ai.log import EvalLog, EvalSample, read_eval_log
from inspect_ai.model import ChatMessageAssistant, ChatMessageTool

from bench.evidence_bench import SCORER_NAME as SCORER


def newest_log(path: str) -> Path:
    p = Path(path)
    if p.is_file():
        return p
    logs = sorted(p.glob("*.eval"))
    if not logs:
        sys.exit(f"no .eval log in {p}")
    return logs[-1]


def tool_calls(sample: EvalSample) -> list[dict]:
    """Every tool call of the sample with its arguments and whether the tool returned an error."""
    errors = {m.tool_call_id: m.error for m in sample.messages if isinstance(m, ChatMessageTool) and m.error}
    calls = []
    for m in sample.messages:
        if isinstance(m, ChatMessageAssistant) and m.tool_calls:
            for tc in m.tool_calls:
                calls.append({"function": tc.function, "arguments": tc.arguments,
                              "error": str(errors[tc.id].message) if tc.id in errors else None})
    return calls


def usage_by_model(sample: EvalSample) -> dict[str, dict]:
    return {name: {"input": u.input_tokens, "output": u.output_tokens, "total": u.total_tokens,
                   "reasoning": getattr(u, "reasoning_tokens", None)} for name, u in (sample.model_usage or {}).items()}


def summarize_sample(sample: EvalSample, agent_model: str) -> dict:
    sc = (sample.scores or {}).get(SCORER)
    md = sc.metadata if sc and sc.metadata else {}
    calls = tool_calls(sample)
    usage = usage_by_model(sample)
    agent_usage = usage.get(agent_model) or next((u for n, u in usage.items() if n == agent_model.split("/", 1)[-1]), {})
    judge_usage = {n: u for n, u in usage.items() if n not in (agent_model, agent_model.split("/", 1)[-1])}
    return {
        "sample_id": sample.id, "epoch": sample.epoch,
        "score": sc.value if sc else None, "explanation": sc.explanation if sc else None,
        "submitted": md.get("submitted"), "limit": sample.limit.type if sample.limit else None,
        "error": str(sample.error.message)[:200] if sample.error else None,
        "criteria": [{k: d.get(k) for k in ("id", "points", "family", "met", "attempts", "explanation")} for d in md.get("criteria", [])],
        "penalties_hit": md.get("penalties_hit"), "families": md.get("families"),
        "n_unparseable": (sc.value or {}).get("n_unparseable") if sc and isinstance(sc.value, dict) else None,
        "tool_calls": calls, "n_tool_calls": len(calls),
        "n_tool_errors": sum(1 for c in calls if c["error"]),
        "retrieved": md.get("retrieved", []), "cited": md.get("cited", []), "cited_unretrieved": md.get("cited_unretrieved", []),
        "judge": md.get("judge"), "judge_prompt_version": md.get("judge_prompt_version"),
        "judge_calls": sum(d.get("attempts", 1) for d in md.get("criteria", [])),
        "tokens_agent": agent_usage, "tokens_judge": judge_usage,
        "total_time_s": round(sample.total_time or 0, 1), "working_time_s": round(sample.working_time or 0, 1),
        "answer": (sample.output.completion or "") if sample.output else "",
    }


def print_sample(s: dict, verbose: bool) -> None:
    sc = s["score"] or {}
    print(f"\n--- sample {s['sample_id']} epoch {s['epoch']} ---")
    print(f"  score: rubric_score={sc.get('rubric_score', float('nan')):.3f}  ({s['explanation']})")
    print(f"  submitted={s['submitted']}  limit={s['limit']}  error={s['error']}  unparseable={s['n_unparseable']}")
    if s["criteria"]:
        print("  criteria: " + "  ".join(f"{d['id']}({d['points']:+d})={'Y' if d['met'] else ('?' if d['met'] is None else 'N')}"
                                       for d in s["criteria"]))
        if verbose:
            for d in s["criteria"]:
                print(f"    {d['id']}: {d['explanation']}")
    print(f"  penalties hit: {s['penalties_hit'] or 'none'}")
    if s["families"]:
        print("  families: " + "  ".join(f"{f}={v['met']:g}/{v['possible']:g}" for f, v in s["families"].items()))
    print(f"  tool calls ({s['n_tool_calls']}, errors {s['n_tool_errors']}):")
    for c in s["tool_calls"]:
        args = json.dumps(c["arguments"], ensure_ascii=False)
        print(f"    {c['function']}({args[:150]}{'...' if len(args) > 150 else ''}){'  ERROR: ' + c['error'][:80] if c['error'] else ''}")
    print(f"  retrieved identifiers ({len(s['retrieved'])}): {', '.join(s['retrieved'][:40])}{' ...' if len(s['retrieved']) > 40 else ''}")
    print(f"  cited: {', '.join(s['cited']) or 'none'}")
    print(f"  cited but not retrieved: {', '.join(s['cited_unretrieved']) or 'none'}")
    a = s["tokens_agent"]
    print(f"  tokens agent: in={a.get('input')} out={a.get('output')} total={a.get('total')}; "
          + "; ".join(f"judge {n}: in={u['input']} out={u['output']} ({s['judge_calls']} calls)" for n, u in s["tokens_judge"].items()))
    print(f"  time: total {s['total_time_s']} s, working {s['working_time_s']} s")
    print(f"  answer ({len(s['answer'])} chars): {s['answer'][:400].replace(chr(10), ' ')}{'...' if len(s['answer']) > 400 else ''}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Summarise an EvidenceAgentBench eval log.")
    ap.add_argument("path", help="a .eval file or a directory (newest .eval is used)")
    ap.add_argument("--verbose", action="store_true", help="print the judge's explanation for every criterion")
    ap.add_argument("--json", action="store_true", help="emit one JSON object per sample instead of text")
    args = ap.parse_args()
    path = newest_log(args.path)
    log: EvalLog = read_eval_log(str(path))
    samples = [summarize_sample(s, log.eval.model) for s in (log.samples or [])]
    if args.json:
        for s in samples:
            print(json.dumps(s, ensure_ascii=False))
        return
    print(f"log: {path}")
    print(f"task={log.eval.task} model={log.eval.model} status={log.status} samples={len(samples)} "
          f"task_args={log.eval.task_args}")
    if log.results:
        for sc in log.results.scores:
            print(f"metrics [{sc.name}{'/' + sc.reducer if sc.reducer else ''}]: "
                  + "  ".join(f"{k}={m.value:.3f}" for k, m in sc.metrics.items()))
    for s in samples:
        print_sample(s, args.verbose)
    if samples:
        tot = sum(s["total_time_s"] for s in samples)
        print(f"\ntotals: {len(samples)} samples, wall {tot:.0f} s ({tot / len(samples):.0f} s per sample), "
              f"tool calls {sum(s['n_tool_calls'] for s in samples)}, judge calls {sum(s['judge_calls'] for s in samples)}, "
              f"agent tokens {sum((s['tokens_agent'] or {}).get('total') or 0 for s in samples)}, "
              f"judge tokens {sum(u['total'] for s in samples for u in s['tokens_judge'].values())}")
    if log.stats:
        print(f"run: started {log.stats.started_at} completed {log.stats.completed_at}")


if __name__ == "__main__":
    main()
