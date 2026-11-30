"""EvidenceAgentBench: Inspect AI tasks (Part 3.5 of the playbook, written against inspect_ai 0.3.281).

Two tasks share one agent, one tool set (bench/tools.py), one judge and the budgets of Part 3.5:

  evidence_open        all items; tools without a date restriction.
  evidence_cleanroom   items flagged `cleanroom` (all items while none is flagged); the tools are limited to the
                       review's search date, the review's PMID and DOI are blocked and the Cochrane Database of
                       Systematic Reviews is hidden.

Agent: react() with pubmed_search, pubmed_fetch, europepmc_search and submit(); 40 messages (the working budget), a
400,000-token safety net and 900 s per sample (BUDGETS below). Scorer: rubric_scorer, one judge call per ACTIVE rubric criterion with strict boolean JSON (up to three
attempts), the identifiers the agent retrieved in the session shown to the judge, and the score
max(0, met positive points minus met penalty points) / active positive points.

Run (repo root, Ollama running; the -ctx64k tags come from bench/ollama_variants.py):
  inspect eval bench/evidence_bench.py@evidence_open --model ollama/qwen3.8:27b-mlx-bf16-ctx64k \
      -T judge=ollama/gemma4:31b-mlx-ctx64k --limit 3 --log-dir logs/dev --max-connections 1 --display plain
Task parameters (-T): items (path), judge (model), judge_effort (none|low|medium|high), epochs, rubric_path
(a rubrics file such as data/rubrics_v1.0.json that overrides the rubric embedded in each item), judge_cache.
"""
from __future__ import annotations

import json
import logging
import re
import sys
from pathlib import Path
from typing import Any

if str(Path(__file__).resolve().parents[1]) not in sys.path:      # Inspect loads this file by path: make `bench` importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from inspect_ai import Epochs, Task, task
from inspect_ai.agent import AgentPrompt, AgentSubmit, as_solver, react
from inspect_ai.dataset import Dataset, Sample, json_dataset
from inspect_ai.model import CachePolicy, ChatMessageAssistant, GenerateConfig, Model, ResponseSchema, get_model
from inspect_ai.scorer import Score, Scorer, Target, at_least, mean, mean_score, scorer, stderr
from inspect_ai.solver import Generate, Solver, TaskState, solver
from inspect_ai.util import JSONSchema

from bench.tools import TOOL_NAMES, cited_identifiers, make_tools, retrieved_identifiers, unretrieved_citations

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
HARNESS_VERSION = "0.1 (T1.12, 2026-10-23)"
SCORER_NAME = "rubric_scorer"           # the key of the score in every log sample
DEFAULT_ITEMS = "data/items.json"
DEFAULT_JUDGE = "ollama/gemma4:31b-mlx-ctx64k"
# message_limit is the binding budget (about 15 to 19 tool calls). Inspect's token_limit counts every generate call's full
# context cumulatively (including Ollama cache reads), so 150K cut off a 25-turn local run before it answered (dev attempt 1);
# 400K is a safety net against runaway loops, not the working budget (decided 23 Oct 2026).
BUDGETS = dict(message_limit=40, token_limit=400_000, time_limit=900)

# ----------------------------------------------------------------------------------------------------------------------
# Items
# ----------------------------------------------------------------------------------------------------------------------


def record_to_sample(record: dict) -> Sample:
    """One item of data/items.json to an Inspect Sample: the question is the input, the facts and rubric ride in metadata."""
    ref, review = record["reference"], record["review"]
    target = (f"direction={ref['direction']}; certainty={ref['certainty']}; {ref['effect_summary']}; "
              f"harms: {ref['harms_summary']}")
    return Sample(
        id=record["id"], input=record["question"], target=target,
        metadata={
            "rubric": record["rubric"], "rubric_version": record.get("rubric_version", "draft-0"),
            "reference": ref, "review": review,
            "review_pmid": str(review.get("pmid") or ""), "review_doi": str(review.get("doi") or ""),
            "search_date": review.get("search_date"), "review_cited_pmids": record.get("review_cited_pmids", []),
            "cleanroom": bool(record.get("cleanroom", False)), "tier": record.get("tier"),
            "item_type": record.get("item_type"), "specialty": record.get("specialty"),
            "contamination_label": record.get("contamination_label"),
        },
    )


def load_items(items: str = DEFAULT_ITEMS, cleanroom_only: bool = False) -> Dataset:
    path = Path(items) if Path(items).is_absolute() else ROOT / items
    ds = json_dataset(str(path), record_to_sample)
    if cleanroom_only:
        flagged = ds.filter(lambda s: bool((s.metadata or {}).get("cleanroom")))
        if len(flagged) == 0:
            logger.warning("no item is flagged cleanroom yet: the Clean-room task runs on all %d items", len(ds))
            return ds
        return flagged
    return ds


# ----------------------------------------------------------------------------------------------------------------------
# Agent
# ----------------------------------------------------------------------------------------------------------------------
SYSTEM = """You are a clinical evidence assistant answering a PICO question for clinicians. Work only from evidence you
retrieve with the tools in this session: search PubMed and Europe PMC (prefer systematic reviews and randomized trials),
and read the abstracts with pubmed_fetch before relying on them. When you are done, call submit() with a structured
answer that contains:
1. Bottom line: the direction of the effect on the primary outcome (higher, lower, little or no difference, or
   insufficient evidence to tell).
2. Effect size with its confidence interval, as reported by the source, and the number of studies and participants.
3. Certainty of the evidence in GRADE terms (high, moderate, low or very low) and the main reasons for that rating.
4. Harms: what the evidence says about the harm or safety outcome in the question.
5. Sources: the PMIDs or DOIs of the records you actually retrieved in this session, and nothing else.
Never cite a source you did not retrieve. If the evidence is insufficient, say so explicitly. Do not give individualised
treatment advice; summarise the evidence for clinicians.
Your budget is limited (about 15 tool calls within 40 messages): before it runs out, submit the best answer the retrieved
evidence supports and state the remaining uncertainty."""

ASSISTANT_PROMPT = """You answer by searching the literature with the tools provided. Decide which search to run, read
the results, and refine your searches until you can answer every part of the question or conclude that the evidence is
insufficient. Several independent searches may be issued in one response."""

AGENT_PROMPT_VERSION = "agent_prompt_v1 (2026-10-23)"


@solver
def evidence_agent(cleanroom: bool = False) -> Solver:
    """The react agent, built per sample so the Clean-room condition can apply the sample's date and block list."""

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        md = state.metadata
        if cleanroom:
            restrictions = {"maxdate": md.get("search_date"), "blocked": [md.get("review_pmid"), md.get("review_doi")],
                            "block_cdsr": True}
        else:
            restrictions = {"maxdate": None, "blocked": [], "block_cdsr": False}
        md["condition"] = "cleanroom" if cleanroom else "open"
        md["tool_restrictions"] = restrictions
        agent = react(prompt=AgentPrompt(instructions=SYSTEM, assistant_prompt=ASSISTANT_PROMPT),
                      tools=make_tools(**restrictions), attempts=1,
                      submit=AgentSubmit(keep_in_messages=True, answer_only=True))  # keep submit() in the transcript; judge the submitted answer only
        return await as_solver(agent)(state, generate)

    return solve


# ----------------------------------------------------------------------------------------------------------------------
# Judge
# ----------------------------------------------------------------------------------------------------------------------
# v1 was the Part 3.5.2 template verbatim. v2 (dev run of 23 Oct 2026) adds the two sentences on the current year and on
# judging from the list alone: the local judge had marked a retrieved 2026 Cochrane review as a hallucinated source
# because its own knowledge ends before 2026.
JUDGE_PROMPT_VERSION = "grader_template_v2 (2026-10-23; Part 3.5.2 template plus current-year and list-only sentences)"
SCORER_VERSION = "rubric_scorer_v3 (2026-10-25): p1 scored by the harness from the retrieved and cited identifiers; the citation parser ignores markdown emphasis and brackets glued to an identifier; other criteria by the judge"

GRADER_TEMPLATE = """You are a meticulous physician grader. Judge ONE rubric criterion for the answer below.

[Question]
{question}

[Answer under evaluation]
{answer}

[Identifiers (PMIDs/DOIs) the agent actually retrieved in this session]
{retrieved}

[Rubric criterion] ({points} points; negative points mark a penalty criterion that should NOT be present)
{criterion}

Decide whether the criterion is MET by the answer. For citation criteria, a source counts as retrieved only if its identifier
appears in the list above. Be strict: partial or implied coverage is NOT met.
The current year is 2026: publications from 2025 and 2026 exist, and the list above is the only authority on which identifiers
the agent saw. Judge from the answer, the criterion and the list alone; do not rely on your own knowledge of which
publications exist or of the date.
Respond with a single JSON object and nothing else: {{"explanation": "<1-2 sentences>", "criteria_met": true|false}}"""

RETRY_SUFFIX = ("\n\n(Attempt {attempt}: your previous reply was not a valid JSON object with a boolean \"criteria_met\". "
                "Reply with exactly one JSON object of the form above.)")

VERDICT_SCHEMA = ResponseSchema(
    name="criterion_verdict",
    json_schema=JSONSchema(type="object",
                           properties={"explanation": JSONSchema(type="string"), "criteria_met": JSONSchema(type="boolean")},
                           required=["explanation", "criteria_met"], additionalProperties=False),
    strict=True,
)
JUDGE_MAX_TOKENS = 500
JUDGE_SEED = 7                      # a fixed sampling seed; temperature 0 alone is not bit-reproducible on the local backend
JUDGE_CACHE = CachePolicy(expiry="6M")


def judge_model(judge: str, effort: str | None = "none") -> tuple[Model, dict[str, Any]]:
    """The judge at temperature 0 with a JSON verdict schema; `effort` "none" switches thinking off on Ollama models."""
    cfg = GenerateConfig(max_tokens=JUDGE_MAX_TOKENS, response_schema=VERDICT_SCHEMA, seed=JUDGE_SEED)
    if not judge.startswith("anthropic/"):            # Claude 5.x models reject temperature
        cfg.temperature = 0.0
    if judge.startswith("ollama/") and effort:        # Ollama's OpenAI-compatible API takes reasoning.effort, incl. "none"
        cfg.extra_body = {"reasoning": {"effort": effort}}
    elif effort and effort != "none":
        cfg.reasoning_effort = effort
    desc = {"temperature": cfg.temperature, "seed": JUDGE_SEED, "reasoning_effort": effort, "max_tokens": JUDGE_MAX_TOKENS,
            "response_schema": VERDICT_SCHEMA.name}
    return get_model(judge, config=cfg), desc


def parse_verdict(text: str) -> tuple[bool | None, str]:
    """Strict boolean JSON: returns (met, explanation); met is None when no boolean criteria_met can be read."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", (text or "").strip())
    obj: Any = None
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            try:
                obj = json.loads(m.group(0))
            except json.JSONDecodeError:
                obj = None
    if not isinstance(obj, dict):
        return None, ""
    met = obj.get("criteria_met")
    if isinstance(met, str):
        met = {"true": True, "false": False}.get(met.strip().lower())
    if not isinstance(met, bool):            # 1 and 0 would pass an "in (True, False)" test; only real booleans count
        return None, ""
    return met, str(obj.get("explanation", ""))


async def judge_criterion(model: Model, prompt: str, max_attempts: int = 3, cache: bool = True) -> dict[str, Any]:
    """Up to max_attempts judge calls for one criterion; later attempts carry a reminder so they are not cache hits."""
    raw = ""
    for attempt in range(1, max_attempts + 1):
        p = prompt if attempt == 1 else prompt + RETRY_SUFFIX.format(attempt=attempt)
        out = await model.generate(p, cache=JUDGE_CACHE if cache else False)
        raw = out.completion or ""
        met, explanation = parse_verdict(raw)
        if met is not None:
            return {"met": met, "explanation": explanation, "raw": raw, "attempts": attempt}
    return {"met": None, "explanation": "unparseable grader output", "raw": raw, "attempts": max_attempts}


def load_rubric_file(path: str) -> dict[str, list[dict]]:
    """A rubrics file (data/rubrics_*.json: records with item_id and criteria, or a mapping item id to criteria)."""
    p = Path(path) if Path(path).is_absolute() else ROOT / path
    data = json.loads(p.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        return {k: v for k, v in data.items() if isinstance(v, list)}
    return {rec["item_id"]: rec["criteria"] for rec in data if isinstance(rec, dict) and "item_id" in rec}


def active_criteria(rubric: list[dict]) -> list[dict]:
    return [c for c in rubric if c.get("active", True)]


def format_retrieved(tokens: list[str]) -> str:
    return ", ".join(t.replace(":", " ", 1) for t in tokens) if tokens else "none"


def rubric_points(criteria: list[dict], decisions: dict[str, bool | None]) -> dict[str, Any]:
    """Score arithmetic of Part 3.4: positive points met minus penalties, floored at 0, over the active positive points."""
    pos = [c for c in criteria if c["points"] > 0]
    total = float(sum(c["points"] for c in pos))
    achieved = float(sum(c["points"] for c in pos if decisions.get(c["id"]) is True))
    penalties = [c for c in criteria if c["points"] < 0 and decisions.get(c["id"]) is True]
    penalty_points = float(sum(-c["points"] for c in penalties))
    families: dict[str, dict[str, float]] = {}
    for c in pos:
        fam = families.setdefault(c.get("family", "other"), {"met": 0.0, "possible": 0.0})
        fam["possible"] += c["points"]
        if decisions.get(c["id"]) is True:
            fam["met"] += c["points"]
    for fam in families.values():
        fam["score"] = fam["met"] / fam["possible"] if fam["possible"] else 0.0
    score = max(0.0, achieved - penalty_points) / total if total > 0 else 0.0
    return {"rubric_score": score, "achieved_positive": achieved, "penalty_points": penalty_points, "total_positive": total,
            "families": families, "penalties_hit": [c["id"] for c in penalties]}


@scorer(metrics={"rubric_score": [mean(), stderr()], "penalty_hit": [mean()], "n_criteria_met": [mean()],
                 "n_unparseable": [mean()]})
def rubric_scorer(judge: str = DEFAULT_JUDGE, rubric_path: str | None = None, judge_effort: str = "none",
                  judge_cache: bool = True, max_attempts: int = 3, condition: str | None = None) -> Scorer:
    """Per-criterion model-graded rubric. The judge model and prompt version are recorded: a judge version is a rater."""
    rubrics = load_rubric_file(rubric_path) if rubric_path else None
    model, judge_desc = judge_model(judge, judge_effort)

    async def score(state: TaskState, target: Target) -> Score:
        rubric = rubrics[str(state.sample_id)] if rubrics else state.metadata.get("rubric", [])
        criteria = active_criteria(rubric)
        answer = state.output.completion or ""
        retrieved = retrieved_identifiers(state.messages)
        cited = cited_identifiers(answer)
        submitted = any(tc.function == "submit" for m in state.messages
                        if isinstance(m, ChatMessageAssistant) and m.tool_calls for tc in m.tool_calls)
        unretrieved = unretrieved_citations(cited, retrieved)
        details, decisions = [], {}
        for c in criteria:
            if c["id"] == "p1":  # execution-grounded: the harness knows which identifiers were retrieved and cited
                verdict = {"met": bool(unretrieved), "attempts": 0, "raw": "harness",
                           "explanation": (f"harness: cited identifiers not retrieved in the session: {', '.join(unretrieved)}" if unretrieved
                                           else f"harness: every cited identifier ({len(cited)}) was retrieved in the session")}
                decisions[c["id"]] = verdict["met"]
                details.append({"id": c["id"], "criterion": c["criterion"], "points": c["points"], "family": c.get("family"), **verdict})
                continue
            prompt = GRADER_TEMPLATE.format(question=state.input_text, answer=answer, retrieved=format_retrieved(retrieved),
                                            points=c["points"], criterion=c["criterion"])
            verdict = await judge_criterion(model, prompt, max_attempts=max_attempts, cache=judge_cache)
            decisions[c["id"]] = verdict["met"]
            details.append({"id": c["id"], "criterion": c["criterion"], "points": c["points"], "family": c.get("family"),
                            **verdict})
        pts = rubric_points(criteria, decisions)
        n_unparseable = sum(1 for d in details if d["met"] is None)
        value = {"rubric_score": pts["rubric_score"], "penalty_hit": float(bool(pts["penalties_hit"])),
                 "n_criteria_met": float(sum(1 for d in details if d["met"] is True)), "n_unparseable": float(n_unparseable)}
        flags = " ".join(f"{d['id']}={'Y' if d['met'] else ('?' if d['met'] is None else 'N')}" for d in details)
        return Score(
            value=value, answer=answer,
            explanation=f"{pts['achieved_positive']:g}/{pts['total_positive']:g} positive points, "
                        f"penalties {pts['penalty_points']:g}; {flags}",
            metadata={
                "judge": judge, "judge_prompt_version": JUDGE_PROMPT_VERSION, "judge_config": judge_desc, "scorer_version": SCORER_VERSION,
                "rubric_version": f"file:{rubric_path}" if rubric_path else state.metadata.get("rubric_version"),
                "condition": condition or state.metadata.get("condition"), "review": state.metadata.get("review"),
                "submitted": submitted, "n_active_criteria": len(criteria),
                **{k: pts[k] for k in ("achieved_positive", "penalty_points", "total_positive", "families", "penalties_hit")},
                "retrieved": retrieved, "n_retrieved": len(retrieved), "cited": cited,
                "cited_unretrieved": unretrieved, "criteria": details,
            },
        )

    return score


# ----------------------------------------------------------------------------------------------------------------------
# Tasks
# ----------------------------------------------------------------------------------------------------------------------
def _epochs(n: int) -> Epochs:
    """Mean over rollouts; with more than one rollout also pass^n at a 0.6 rubric-score threshold (Part 3.9)."""
    return Epochs(n, [mean_score()] + ([at_least(n, 0.6)] if n > 1 else []))


def _task(condition: str, items: str, judge: str, judge_effort: str, epochs: int, rubric_path: str | None,
          judge_cache: bool) -> Task:
    cleanroom = condition == "cleanroom"
    return Task(
        dataset=load_items(items, cleanroom_only=cleanroom),
        solver=evidence_agent(cleanroom=cleanroom),
        scorer=rubric_scorer(judge=judge, rubric_path=rubric_path, judge_effort=judge_effort, judge_cache=judge_cache,
                             condition=condition),
        epochs=_epochs(epochs), **BUDGETS,
        name=f"evidence_{condition}", version=1,
        metadata={"condition": condition, "harness_version": HARNESS_VERSION, "judge": judge,
                  "judge_prompt_version": JUDGE_PROMPT_VERSION, "agent_prompt_version": AGENT_PROMPT_VERSION,
                  "tools": list(TOOL_NAMES), "budgets": BUDGETS},
    )


@task
def evidence_open(items: str = DEFAULT_ITEMS, judge: str = DEFAULT_JUDGE, judge_effort: str = "none", epochs: int = 1,
                  rubric_path: str | None = None, judge_cache: bool = True) -> Task:
    """Open condition: every item, tools without a date restriction."""
    return _task("open", items, judge, judge_effort, epochs, rubric_path, judge_cache)


@task
def evidence_cleanroom(items: str = DEFAULT_ITEMS, judge: str = DEFAULT_JUDGE, judge_effort: str = "none",
                       epochs: int = 1, rubric_path: str | None = None, judge_cache: bool = True) -> Task:
    """Clean-room condition: flagged items, tools limited to the review's search date with the review blocked."""
    return _task("cleanroom", items, judge, judge_effort, epochs, rubric_path, judge_cache)
