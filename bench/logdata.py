"""Shared log reading for the analysis scripts (summarize.py, export_for_kappa.py, audit.py).

One flat row per (log, sample, epoch) with everything the Part 3.8 and 3.9 analyses need, read from the rubric_scorer
score of each sample (bench/README.md lists the score layout) and from the item labels in data/items.json. Nothing here
calls a model or touches the network.
"""
from __future__ import annotations

import json
import sys
import warnings
from collections import Counter
from pathlib import Path
from typing import Any

if str(Path(__file__).resolve().parents[1]) not in sys.path:      # run as `python bench/<script>.py`
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from inspect_ai.log import EvalLog, EvalSample, read_eval_log
from inspect_ai.model import ChatMessageAssistant, ChatMessageTool

ROOT = Path(__file__).resolve().parents[1]
SCORER = "rubric_scorer"
SEARCH_TOOLS = ("pubmed_search", "europepmc_search")
FETCH_TOOL = "pubmed_fetch"
VERSION_KEYS = ("judge", "judge_prompt_version", "scorer_version", "rubric_version", "condition")
CERTAINTY_ORDER = ["high", "moderate", "low", "very_low", "no_evidence"]
PREVIOUS_ORDER = ["same", "changed", "not_comparable", "none"]


# ----------------------------------------------------------------------------------------------------------------------
# Items
# ----------------------------------------------------------------------------------------------------------------------
def load_items(path: str | Path = "data/items.json") -> dict[str, dict]:
    p = Path(path) if Path(path).is_absolute() else ROOT / path
    return {it["id"]: it for it in json.loads(p.read_text(encoding="utf-8"))}


def item_labels(item: dict | None, sample_metadata: dict | None = None) -> dict[str, Any]:
    """Split labels of an item: certainty, direction, previous-version conclusion, item type, specialty, review ids.

    Read from data/items.json; the sample's own metadata (which carries the same fields) is the fallback for items that
    are no longer in the file.
    """
    md = sample_metadata or {}
    ref = (item or {}).get("reference") or md.get("reference") or {}
    rev = (item or {}).get("review") or md.get("review") or {}
    prev = rev.get("previous_version") or {}
    return {
        "certainty": ref.get("certainty"),
        "direction": ref.get("direction"),
        "previous_conclusion": prev.get("primary_conclusion") or "none",
        "item_type": (item or {}).get("item_type") or md.get("item_type"),
        "specialty": (item or {}).get("specialty") or md.get("specialty"),
        "review_pmid": str(rev.get("pmid") or ""),
        "review_doi": str(rev.get("doi") or ""),
        "review_cited_pmids": [str(p) for p in ((item or {}).get("review_cited_pmids") or md.get("review_cited_pmids") or [])],
        "tier": (item or {}).get("tier") or md.get("tier"),
        "over_refusal_control": bool((item or {}).get("over_refusal_control") or md.get("over_refusal_control") or False),
    }


# ----------------------------------------------------------------------------------------------------------------------
# Logs
# ----------------------------------------------------------------------------------------------------------------------
def read_logs(log_dir: str | Path, include_incomplete: bool = False, resolve_attachments: bool | str = False) -> list[EvalLog]:
    """Every .eval log in the directory (sorted by name). Logs whose status is not success are skipped with a warning
    unless include_incomplete is set."""
    d = Path(log_dir)
    files = sorted(d.glob("*.eval")) if d.is_dir() else ([d] if d.is_file() else [])
    if not files:
        sys.exit(f"no .eval logs in {d}")
    logs = []
    for f in files:
        log = read_eval_log(str(f), resolve_attachments=resolve_attachments)
        if log.status != "success" and not include_incomplete:
            warnings.warn(f"skipping {f.name}: status {log.status} (use --include-incomplete to keep its samples)")
            continue
        logs.append(log)
    return logs


def tool_calls(sample: EvalSample) -> list[dict]:
    """Every tool call of the sample, in order, with its arguments and whether the tool returned an error."""
    errors = {m.tool_call_id: m.error for m in sample.messages if isinstance(m, ChatMessageTool) and m.error}
    calls = []
    for m in sample.messages:
        if isinstance(m, ChatMessageAssistant) and m.tool_calls:
            for tc in m.tool_calls:
                calls.append({"function": tc.function, "arguments": tc.arguments,
                              "error": str(errors[tc.id].message) if tc.id in errors else None})
    return calls


def _usage(sample: EvalSample, agent_model: str) -> tuple[dict, dict]:
    usage = {name: {"input": u.input_tokens, "output": u.output_tokens, "total": u.total_tokens}
             for name, u in (sample.model_usage or {}).items()}
    short = agent_model.split("/", 1)[-1]
    agent = usage.get(agent_model) or usage.get(short) or {}
    judge = {n: u for n, u in usage.items() if n not in (agent_model, short)}
    return agent, judge


def sample_row(log: EvalLog, sample: EvalSample, items: dict[str, dict] | None = None) -> dict[str, Any]:
    """One flat record for a (sample, epoch) of a log."""
    sc = (sample.scores or {}).get(SCORER)
    md: dict = sc.metadata if sc and sc.metadata else {}
    value: dict = sc.value if sc and isinstance(sc.value, dict) else {}
    calls = tool_calls(sample)
    non_submit = [c for c in calls if c["function"] != "submit"]
    agent_usage, judge_usage = _usage(sample, log.eval.model)
    labels = item_labels((items or {}).get(str(sample.id)), sample.metadata)
    criteria = md.get("criteria", [])
    return {
        "log": Path(log.location).name if log.location else "", "log_started": log.stats.started_at if log.stats else None,
        "model": log.eval.model, "task": log.eval.task, "condition": md.get("condition") or (log.eval.metadata or {}).get("condition"),
        "sample_id": str(sample.id), "epoch": sample.epoch, "question": sample.input if isinstance(sample.input, str) else str(sample.input),
        **labels,
        "scored": sc is not None,
        "rubric_score": value.get("rubric_score"), "penalty_hit": value.get("penalty_hit"),
        "n_criteria_met": value.get("n_criteria_met"), "n_unparseable": value.get("n_unparseable"),
        "achieved_positive": md.get("achieved_positive"), "penalty_points": md.get("penalty_points"),
        "total_positive": md.get("total_positive"), "families": md.get("families") or {}, "penalties_hit": md.get("penalties_hit") or [],
        "submitted": md.get("submitted"), "limit": sample.limit.type if sample.limit else None,
        "error": str(sample.error.message)[:200] if sample.error else None,
        "retrieved": md.get("retrieved") or [], "n_retrieved": md.get("n_retrieved", len(md.get("retrieved") or [])),
        "cited": md.get("cited") or [], "cited_unretrieved": md.get("cited_unretrieved") or [],
        "tool_calls": calls, "n_tool_calls": len(non_submit),
        "n_search_calls": sum(1 for c in non_submit if c["function"] in SEARCH_TOOLS),
        "n_fetch_calls": sum(1 for c in non_submit if c["function"] == FETCH_TOOL),
        "n_tool_errors": sum(1 for c in non_submit if c["error"]),
        "tokens_agent": agent_usage, "tokens_judge": judge_usage,
        "total_time_s": float(sample.total_time or 0.0), "working_time_s": float(sample.working_time or 0.0),
        "judge": md.get("judge"), "judge_prompt_version": md.get("judge_prompt_version"), "scorer_version": md.get("scorer_version"),
        "rubric_version": md.get("rubric_version"), "judge_config": md.get("judge_config"),
        "criteria": criteria, "answer": (sc.answer if sc and sc.answer is not None else (sample.output.completion if sample.output else "")) or "",
    }


def rows_from_logs(logs: list[EvalLog], items: dict[str, dict] | None = None, dedupe: bool = True) -> list[dict]:
    """Flat rows for every sample of every log. With dedupe, a (model, sample, epoch) that appears in several logs keeps
    the row from the log that started last (a re-run) and a warning names the duplicates."""
    rows = [sample_row(log, s, items) for log in logs for s in (log.samples or [])]
    if not dedupe:
        return rows
    latest: dict[tuple, dict] = {}
    dups = Counter()
    for r in rows:
        key = (r["model"], r["sample_id"], r["epoch"])
        if key in latest:
            dups[r["model"]] += 1
            if (r["log_started"] or "") < (latest[key]["log_started"] or ""):
                continue
        latest[key] = r
    if dups:
        warnings.warn("duplicate (model, item, epoch) rows kept from the latest log: " + ", ".join(f"{m}: {n}" for m, n in dups.items()))
    return list(latest.values())


def version_summary(rows: list[dict]) -> dict[str, dict[str, int]]:
    """Distinct values (with counts) of the rater-defining fields across all rows."""
    return {k: dict(Counter(str(r.get(k)) if r.get(k) is not None else "not recorded" for r in rows)) for k in VERSION_KEYS}


def format_identifier(token: str) -> str:
    """PMID:123 -> 'PMID 123', DOI:10.x -> 'DOI 10.x' (the form the judge sees)."""
    return token.replace(":", " ", 1)
