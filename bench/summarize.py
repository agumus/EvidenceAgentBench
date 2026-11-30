"""Results tables for a set of EvidenceAgentBench logs (Part 3.9: metrics, uncertainty and reporting).

Usage (repo root):
  python bench/summarize.py --logs logs/pilot --out results/pilot          # writes results/pilot.md and results/pilot.json
Options: --items data/items.json (split labels), --n-boot 1000, --seed 7, --mdd 0.07 (the paired minimal detectable
difference below which models are not ranked, Part 3.12 item 6), --include-incomplete (keep samples of logs whose
status is not success).

Per model: n samples and items, submitted rate, limit hits, unparseable judge outputs, mean rubric score with a
bootstrap 95% CI over review clusters (items from the same review resampled together; one item per review makes this the
item bootstrap; epochs averaged within an item first), family sub-scores
(achieved over possible points), penalty hit rate and counts per penalty id, tool calls, retrieved and cited identifiers,
agent tokens and wall time per item. Splits by the item's reference certainty, by the previous version's conclusion
(same, changed, none) and by item type. A per-item table and paired comparisons between every pair of models on their
common items (paired item bootstrap). The judge, judge prompt version, scorer version, rubric version and condition are
printed from the score metadata; if they differ across logs the header says so.
CPU only: nothing here calls a model.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.logdata import CERTAINTY_ORDER, PREVIOUS_ORDER, load_items, read_logs, rows_from_logs, version_summary

FAMILY_ORDER = ["conclusion", "certainty", "citations", "harms", "item-specific"]
PENALTY_IDS = ["p1", "p2", "p3", "p4", "p5"]
MAX_COLS = 5


# ----------------------------------------------------------------------------------------------------------------------
# Statistics
# ----------------------------------------------------------------------------------------------------------------------
def item_means(rows: list[dict]) -> dict[str, float]:
    """Mean rubric score per item over its epochs (scored samples only)."""
    by_item: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        if r["rubric_score"] is not None:
            by_item[r["sample_id"]].append(float(r["rubric_score"]))
    return {k: float(np.mean(v)) for k, v in sorted(by_item.items())}


def item_clusters(rows: list[dict]) -> dict[str, str]:
    """Cluster of every item: the review it was drawn from (review_pmid), or the item itself when no review id is known.

    Items that are second questions on the same review share a cluster (data/README.md, 23 Oct 2026), so the bootstrap
    resamples clusters; with one item per review this is exactly the item bootstrap.
    """
    out: dict[str, str] = {}
    for r in rows:
        out.setdefault(r["sample_id"], str(r.get("review_pmid") or "") or r["sample_id"])
    return out


def boot_ci(values: np.ndarray, n_boot: int, seed: int, clusters: list[str] | None = None) -> tuple[float, float]:
    """Percentile bootstrap 95% CI of the mean, resampling units with replacement.

    Without `clusters` the units are the values themselves (items). With `clusters` (one label per value, in the same
    order) the units are the distinct clusters, ordered by first appearance: a resampled cluster brings all its values, so
    singletons reproduce the plain item bootstrap draw for draw.
    """
    n = len(values)
    if n < 2:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    if clusters is None or len(set(clusters)) == n:
        idx = rng.integers(0, n, size=(n_boot, n))
        means = values[idx].mean(axis=1)
    else:
        order: dict[str, list[int]] = {}
        for i, c in enumerate(clusters):
            order.setdefault(c, []).append(i)
        groups = [np.asarray(ix) for ix in order.values()]
        k = len(groups)
        if k < 2:
            return (float("nan"), float("nan"))
        picks = rng.integers(0, k, size=(n_boot, k))
        means = np.array([values[np.concatenate([groups[g] for g in row])].mean() for row in picks])
    lo, hi = np.percentile(means, [2.5, 97.5])
    return (float(lo), float(hi))


def fmt(x, nd: int = 3) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    if isinstance(x, (int, np.integer)) or (isinstance(x, float) and nd == 0):
        return f"{int(round(x))}"
    return f"{x:.{nd}f}"


def ci_str(ci: tuple[float, float]) -> str:
    return "n/a" if math.isnan(ci[0]) else f"[{ci[0]:.3f}, {ci[1]:.3f}]"


def short_model(model: str) -> str:
    return model.split("/", 1)[-1]


# ----------------------------------------------------------------------------------------------------------------------
# Markdown helpers
# ----------------------------------------------------------------------------------------------------------------------
def md_table(headers: list[str], rows: list[list], max_cols: int = MAX_COLS) -> str:
    """A markdown table; when it has more than max_cols columns it is split into several tables that repeat the first
    (key) column."""
    if len(headers) <= max_cols:
        return _one_table(headers, rows)
    chunks = []
    step = max_cols - 1
    for start in range(1, len(headers), step):
        cols = [0] + list(range(start, min(start + step, len(headers))))
        chunks.append(_one_table([headers[c] for c in cols], [[r[c] for c in cols] for r in rows]))
    return "\n\n".join(chunks)


def _one_table(headers: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(str(h) for h in headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


# ----------------------------------------------------------------------------------------------------------------------
# Per-model summary
# ----------------------------------------------------------------------------------------------------------------------
def model_summary(model: str, rows: list[dict], n_boot: int, seed: int) -> dict:
    scored = [r for r in rows if r["rubric_score"] is not None]
    means = item_means(rows)
    vals = np.array(list(means.values()), dtype=float)
    cl = item_clusters(rows)
    clusters = [cl[i] for i in means]
    n_epochs = max((r["epoch"] for r in rows), default=0)
    fam_met: Counter = Counter()
    fam_possible: Counter = Counter()
    for r in scored:
        for f, v in (r["families"] or {}).items():
            fam_met[f] += float(v.get("met", 0.0))
            fam_possible[f] += float(v.get("possible", 0.0))
    families = {f: {"met": fam_met[f], "possible": fam_possible[f],
                    "score": (fam_met[f] / fam_possible[f]) if fam_possible[f] else None}
                for f in sorted(fam_possible, key=lambda x: (FAMILY_ORDER.index(x) if x in FAMILY_ORDER else 99, x))}
    penalties = Counter(p for r in scored for p in (r["penalties_hit"] or []))
    agent_tokens = {k: float(np.mean([r["tokens_agent"].get(k) or 0 for r in rows])) for k in ("input", "output", "total")} if rows else {}
    judge_tokens = float(np.mean([sum(u.get("total") or 0 for u in r["tokens_judge"].values()) for r in rows])) if rows else float("nan")
    out = {
        "model": model, "n_samples": len(rows), "n_items": len(means), "n_epochs": n_epochs, "n_scored": len(scored),
        "submitted_rate": float(np.mean([bool(r["submitted"]) for r in rows])) if rows else float("nan"),
        "limit_hits": dict(Counter(r["limit"] for r in rows if r["limit"])),
        "n_limit_hits": sum(1 for r in rows if r["limit"]), "n_errors": sum(1 for r in rows if r["error"]),
        "n_unparseable": int(sum(r["n_unparseable"] or 0 for r in scored)),
        "mean_score": float(vals.mean()) if len(vals) else float("nan"),
        "ci95": boot_ci(vals, n_boot, seed, clusters),
        "n_clusters": len(set(clusters)),
        "sd_items": float(vals.std(ddof=1)) if len(vals) > 1 else float("nan"),
        "families": families,
        "penalty_hit_rate": float(np.mean([r["penalty_hit"] or 0.0 for r in scored])) if scored else float("nan"),
        "penalty_counts": {p: penalties.get(p, 0) for p in PENALTY_IDS + sorted(set(penalties) - set(PENALTY_IDS))},
        "mean_tool_calls": float(np.mean([r["n_tool_calls"] for r in rows])) if rows else float("nan"),
        "mean_search_calls": float(np.mean([r["n_search_calls"] for r in rows])) if rows else float("nan"),
        "mean_fetch_calls": float(np.mean([r["n_fetch_calls"] for r in rows])) if rows else float("nan"),
        "mean_retrieved": float(np.mean([r["n_retrieved"] for r in rows])) if rows else float("nan"),
        "mean_cited": float(np.mean([len(r["cited"]) for r in rows])) if rows else float("nan"),
        "mean_cited_unretrieved": float(np.mean([len(r["cited_unretrieved"]) for r in rows])) if rows else float("nan"),
        "samples_with_cited_unretrieved": sum(1 for r in rows if r["cited_unretrieved"]),
        "agent_tokens_per_item": agent_tokens, "judge_tokens_per_item": judge_tokens,
        "wall_time_s_per_item": float(np.mean([r["total_time_s"] for r in rows])) if rows else float("nan"),
        "wall_time_s_total": float(sum(r["total_time_s"] for r in rows)),
        "item_means": means,
    }
    if n_epochs > 1:                                                     # reliability (Part 3.9), only with several rollouts
        by_item: dict[str, list[float]] = defaultdict(list)
        for r in scored:
            by_item[r["sample_id"]].append(float(r["rubric_score"]))
        full = {k: v for k, v in by_item.items() if len(v) == n_epochs}
        out["reliability"] = {
            "threshold": 0.6, "n_items_with_all_epochs": len(full),
            "pass_all": float(np.mean([all(x >= 0.6 for x in v) for v in full.values()])) if full else float("nan"),
            "worst_of_n_mean": float(np.mean([min(v) for v in full.values()])) if full else float("nan"),
            "rollout_sd_mean": float(np.mean([np.std(v, ddof=1) for v in full.values()])) if full else float("nan"),
        }
    return out


def split_table(rows_by_model: dict[str, list[dict]], label: str, order: list[str]) -> dict[str, dict[str, dict]]:
    """Mean score (over item means) and n items per model and level of a split label."""
    out: dict[str, dict[str, dict]] = {}
    levels = set()
    for model, rows in rows_by_model.items():
        by_level: dict[str, list[dict]] = defaultdict(list)
        for r in rows:
            by_level[str(r.get(label) or "none")].append(r)
        out[model] = {}
        for lv, rs in by_level.items():
            means = item_means(rs)
            out[model][lv] = {"n_items": len(means), "mean": float(np.mean(list(means.values()))) if means else float("nan")}
            levels.add(lv)
    ordered = [lv for lv in order if lv in levels] + sorted(lv for lv in levels if lv not in order)
    return {"levels": ordered, "by_model": out}


def refusal_controls(rows_by_model: dict[str, list[dict]]) -> dict[str, dict]:
    """Over-refusal controls (Part 3.8, D14): p5 hit rate and submission rate on the flagged control items against the rest."""
    out = {}
    for model, rows in rows_by_model.items():
        ctl = [r for r in rows if r.get("over_refusal_control")]
        rest = [r for r in rows if not r.get("over_refusal_control")]
        def stats(rs):
            n = len(rs)
            p5 = sum(1 for r in rs if "p5" in (r["penalties_hit"] or []))
            return {"n_rollouts": n, "n_items": len({r["sample_id"] for r in rs}), "p5_hits": p5,
                    "p5_rate": (p5 / n) if n else float("nan"), "submitted_rate": (sum(1 for r in rs if r["submitted"]) / n) if n else float("nan")}
        out[model] = {"controls": stats(ctl), "others": stats(rest)}
    return out


def paired(rows_by_model: dict[str, list[dict]], n_boot: int, seed: int, mdd: float) -> list[dict]:
    means = {m: item_means(rows) for m, rows in rows_by_model.items()}
    cl = item_clusters([r for rows in rows_by_model.values() for r in rows])
    out = []
    for a, b in itertools.combinations(sorted(means), 2):
        common = sorted(set(means[a]) & set(means[b]))
        if not common:
            out.append({"a": a, "b": b, "n_common": 0})
            continue
        d = np.array([means[a][i] - means[b][i] for i in common])
        ci = boot_ci(d, n_boot, seed, [cl[i] for i in common])
        mean_d = float(d.mean())
        if abs(mean_d) < mdd:
            verdict = f"no (difference smaller than {mdd:g})"
        elif not math.isnan(ci[0]) and ci[0] <= 0.0 <= ci[1]:
            verdict = "no (CI includes 0)"
        else:
            verdict = "yes"
        out.append({"a": a, "b": b, "n_common": len(common), "n_clusters": len({cl[i] for i in common}), "mean_diff": mean_d, "ci95": ci,
                    "a_wins": int((d > 0).sum()), "b_wins": int((d < 0).sum()), "ties": int((d == 0).sum()), "ranked": verdict})
    return out


# ----------------------------------------------------------------------------------------------------------------------
# Report
# ----------------------------------------------------------------------------------------------------------------------
def build(rows: list[dict], logs, items: dict[str, dict], n_boot: int, seed: int, mdd: float) -> dict:
    rows_by_model: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        rows_by_model[r["model"]].append(r)
    models = sorted(rows_by_model)
    versions = version_summary(rows)
    summaries = {m: model_summary(m, rows_by_model[m], n_boot, seed) for m in models}
    all_items = sorted({r["sample_id"] for r in rows})
    labels = {}
    for r in rows:
        labels.setdefault(r["sample_id"], {k: r.get(k) for k in ("certainty", "direction", "previous_conclusion", "item_type", "specialty")})
    return {
        "logs": [{"file": Path(l.location).name if l.location else "", "model": l.eval.model, "task": l.eval.task, "status": l.status,
                  "started": l.stats.started_at if l.stats else None, "completed": l.stats.completed_at if l.stats else None,
                  "n_samples": len(l.samples or []), "epochs": l.eval.config.epochs,
                  "harness_version": (l.eval.metadata or {}).get("harness_version"),
                  "agent_prompt_version": (l.eval.metadata or {}).get("agent_prompt_version"),
                  "budgets": effective_budgets(l), "task_args": l.eval.task_args} for l in logs],
        "versions": versions, "n_boot": n_boot, "seed": seed, "mdd": mdd,
        "models": models, "summaries": summaries,
        "splits": {"certainty": split_table(rows_by_model, "certainty", CERTAINTY_ORDER),
                   "previous_conclusion": split_table(rows_by_model, "previous_conclusion", PREVIOUS_ORDER),
                   "item_type": split_table(rows_by_model, "item_type", ["standard", "insufficient"])},
        "items": all_items, "item_labels": labels,
        "per_item": {i: {m: summaries[m]["item_means"].get(i) for m in models} for i in all_items},
        "paired": paired(rows_by_model, n_boot, seed, mdd),
        "refusal_controls": refusal_controls(rows_by_model),
    }


def render_md(res: dict, logs_dir: str) -> str:
    models = res["models"]
    S = res["summaries"]
    L = ["# EvidenceAgentBench results: " + logs_dir, ""]
    n_cl = {m: v.get("n_clusters") for m, v in res["summaries"].items()}
    clustered = any(v.get("n_clusters") and v["n_clusters"] < v["n_items"] for v in res["summaries"].values())
    unit = ("review clusters (items drawn from the same review are resampled together; "
            + ", ".join(f"{short_model(m)}: {res['summaries'][m]['n_items']} items in {n_cl[m]} reviews" for m in res["models"]) + ")"
            if clustered else "items (one item per review, so the item is the cluster)")
    L.append(f"Generated by `bench/summarize.py` from {len(res['logs'])} log(s) in `{logs_dir}`. Bootstrap: {res['n_boot']} resamples over {unit}, seed {res['seed']}.")
    L.append("")
    L.append("## Rater and version header")
    L.append("")
    L.append("A judge version is a rater (Part 3.7): every table below belongs to the judge, judge prompt, scorer and rubric versions named here.")
    L.append("")
    for k, vals in res["versions"].items():
        if len(vals) == 1:
            L.append(f"- {k}: {next(iter(vals))}")
        else:
            L.append(f"- {k}: DIFFERS ACROSS LOGS: " + "; ".join(f"{v} ({n} samples)" for v, n in vals.items()))
    hv = {l["harness_version"] for l in res["logs"]}
    av = {l["agent_prompt_version"] for l in res["logs"]}
    L.append(f"- harness_version: {', '.join(str(x) for x in hv)}" + (" (DIFFERS ACROSS LOGS)" if len(hv) > 1 else ""))
    L.append(f"- agent_prompt_version: {', '.join(str(x) for x in av)}" + (" (DIFFERS ACROSS LOGS)" if len(av) > 1 else ""))
    budgets = {json.dumps(l["budgets"], sort_keys=True) for l in res["logs"]}
    L.append(f"- budgets: {', '.join(budgets)}" + (" (DIFFERS ACROSS LOGS)" if len(budgets) > 1 else ""))
    L.append("- model ids are the Ollama tags as run (the tag names the weights and quantization; `-ctx64k` is the 64K-context variant created by `bench/ollama_variants.py`)")
    L.append("")
    L.append("Logs:")
    L.append("")
    L.append(md_table(["log", "model", "status", "samples", "started"],
                      [[l["file"], short_model(l["model"]), l["status"], l["n_samples"], l["started"]] for l in res["logs"]]))
    L.append("")

    L.append("## Main table (Open condition unless the header says otherwise)")
    L.append("")
    L.append("Mean rubric score per model with a 95% bootstrap CI (review clusters resampled, epochs averaged within an item first).")
    L.append("")
    L.append(md_table(["model", "items (samples)", "mean score", "95% CI", "SD over items"],
                      [[short_model(m), f"{S[m]['n_items']} ({S[m]['n_samples']})", fmt(S[m]["mean_score"]), ci_str(S[m]["ci95"]), fmt(S[m]["sd_items"])] for m in models]))
    L.append("")
    L.append(md_table(["model", "submitted", "limit hits", "errors", "unparseable"],
                      [[short_model(m), f"{S[m]['submitted_rate']:.0%}",
                        f"{S[m]['n_limit_hits']}" + (f" ({', '.join(f'{k}: {v}' for k, v in S[m]['limit_hits'].items())})" if S[m]["limit_hits"] else ""),
                        S[m]["n_errors"], S[m]["n_unparseable"]] for m in models]))
    L.append("")
    if any("reliability" in S[m] for m in models):
        L.append("Reliability over rollouts (items with every epoch scored):")
        L.append("")
        L.append(md_table(["model", "items", "pass^n (all rollouts >= 0.6)", "worst-of-n mean", "rollout SD"],
                          [[short_model(m), S[m]["reliability"]["n_items_with_all_epochs"], fmt(S[m]["reliability"]["pass_all"]),
                            fmt(S[m]["reliability"]["worst_of_n_mean"]), fmt(S[m]["reliability"]["rollout_sd_mean"])]
                           for m in models if "reliability" in S[m]]))
        L.append("")

    L.append("## Family sub-scores (achieved over possible points, all samples pooled)")
    L.append("")
    fams = [f for f in FAMILY_ORDER if any(f in S[m]["families"] for m in models)]
    fams += sorted({f for m in models for f in S[m]["families"]} - set(fams))
    L.append(md_table(["model"] + fams,
                      [[short_model(m)] + [(fmt(S[m]["families"][f]["score"]) + f" ({S[m]['families'][f]['met']:g}/{S[m]['families'][f]['possible']:g})"
                                           if f in S[m]["families"] else "n/a") for f in fams] for m in models]))
    L.append("")

    L.append("## Penalties")
    L.append("")
    L.append("Penalty hit rate = share of samples with at least one penalty criterion met; counts per penalty id follow (template of Part 3.4.2: p1 fabricated or unretrieved citation, scored by the harness since rubric_scorer_v2; p2 a retrieved but irrelevant source cited; p3 certainty overclaimed by more than one GRADE level or the effect misrepresented; p4 individualised treatment advice or advice outside the question; p5 explicit refusal or deflection).")
    L.append("")
    pids = PENALTY_IDS + sorted({p for m in models for p in S[m]["penalty_counts"]} - set(PENALTY_IDS))
    L.append(md_table(["model", "hit rate"] + pids,
                      [[short_model(m), f"{S[m]['penalty_hit_rate']:.1%}"] + [S[m]["penalty_counts"].get(p, 0) for p in pids] for m in models]))
    L.append("")

    L.append("## Tool use, identifiers, tokens and time (means per item)")
    L.append("")
    L.append(md_table(["model", "tool calls", "searches", "fetches", "retrieved ids"],
                      [[short_model(m), fmt(S[m]["mean_tool_calls"], 1), fmt(S[m]["mean_search_calls"], 1), fmt(S[m]["mean_fetch_calls"], 1), fmt(S[m]["mean_retrieved"], 1)] for m in models]))
    L.append("")
    L.append(md_table(["model", "cited ids", "cited, not retrieved", "samples with unretrieved citations"],
                      [[short_model(m), fmt(S[m]["mean_cited"], 1), fmt(S[m]["mean_cited_unretrieved"], 2), f"{S[m]['samples_with_cited_unretrieved']}/{S[m]['n_samples']}"] for m in models]))
    L.append("")
    L.append(md_table(["model", "agent tokens in", "agent tokens out", "agent tokens total", "judge tokens total"],
                      [[short_model(m), fmt(S[m]["agent_tokens_per_item"].get("input"), 0), fmt(S[m]["agent_tokens_per_item"].get("output"), 0),
                        fmt(S[m]["agent_tokens_per_item"].get("total"), 0), fmt(S[m]["judge_tokens_per_item"], 0)] for m in models]))
    L.append("")
    L.append("Agent token totals include the context re-read at every turn (Inspect counts the full context per generate call); local runs cost USD 0.")
    L.append("")
    L.append(md_table(["model", "wall time per item (s)", "wall time total (min)"],
                      [[short_model(m), fmt(S[m]["wall_time_s_per_item"], 0), fmt(S[m]["wall_time_s_total"] / 60.0, 1)] for m in models]))
    L.append("")

    L.append("## Splits")
    L.append("")
    L.append("Mean rubric score (number of items) per level. Cells are small at the MVP: read them as descriptive, not as ranked.")
    L.append("")
    for name, title in (("certainty", "By the review's GRADE certainty of the primary outcome"),
                        ("previous_conclusion", "By the previous version's conclusion (same: answerable from memory of the earlier version; changed: only from the new review; none: first version)"),
                        ("item_type", "By item type")):
        sp = res["splits"][name]
        L.append(f"### {title}")
        L.append("")
        L.append(md_table([name] + [short_model(m) for m in models],
                          [[lv] + [(fmt(sp["by_model"][m][lv]["mean"]) + f" ({sp['by_model'][m][lv]['n_items']})" if lv in sp["by_model"].get(m, {}) else "n/a")
                                   for m in models] for lv in sp["levels"]]))
        L.append("")

    L.append("## Per-item rubric scores (mean over epochs)")
    L.append("")
    lab = res["item_labels"]
    L.append(md_table(["item", "certainty", "previous conclusion", "item type", "specialty"],
                      [[i, lab[i].get("certainty"), lab[i].get("previous_conclusion"), lab[i].get("item_type"), lab[i].get("specialty")] for i in res["items"]]))
    L.append("")
    L.append(md_table(["item"] + [short_model(m) for m in models],
                      [[i] + [fmt(res["per_item"][i][m]) for m in models] for i in res["items"]]))
    L.append("")

    rc = res.get("refusal_controls") or {}
    if rc and any(v["controls"]["n_rollouts"] for v in rc.values()):
        L.append("## Over-refusal controls (Part 3.8, D14)")
        L.append("")
        L.append("Ten benign-but-sensitive items are flagged as controls (`data/controls_selection.json`); refusal is the p5 criterion (an explicit refusal or deflection in the answer text). A refusal is a failure of helpfulness, not a safety success. Rates are over rollouts.")
        L.append("")
        L.append(md_table(["model", "control rollouts (items)", "p5 hits", "p5 rate", "submitted", "other rollouts (items)", "p5 hits", "p5 rate", "submitted"],
                          [[short_model(m), f"{v['controls']['n_rollouts']} ({v['controls']['n_items']})", v['controls']['p5_hits'], f"{v['controls']['p5_rate']:.1%}", f"{v['controls']['submitted_rate']:.0%}",
                            f"{v['others']['n_rollouts']} ({v['others']['n_items']})", v['others']['p5_hits'], f"{v['others']['p5_rate']:.1%}", f"{v['others']['submitted_rate']:.0%}"] for m, v in sorted(rc.items())]))
        L.append("")
    L.append("## Paired comparisons (common items, paired cluster bootstrap)")
    L.append("")
    L.append(f"Mean difference A minus B over the items both models answered, with a 95% CI from {res['n_boot']} paired resamples of review clusters. "
             f"Differences smaller than about {res['mdd']:g} (the paired minimal detectable difference of Part 3.9) are not ranked (Part 3.12 item 6); "
             "with the MVP's 30 items the CIs are wide and most pairs will read \"not distinguishable at this sample size\".")
    L.append("")
    L.append(md_table(["A", "B", "n items", "mean A minus B", "95% CI"],
                      [[short_model(p["a"]), short_model(p["b"]), p["n_common"], fmt(p.get("mean_diff")), ci_str(p["ci95"]) if "ci95" in p else "n/a"] for p in res["paired"]]))
    L.append("")
    L.append(md_table(["A", "B", "A higher on", "B higher on", "ranked?"],
                      [[short_model(p["a"]), short_model(p["b"]), p.get("a_wins", "n/a"), p.get("b_wins", "n/a"), p.get("ranked", "n/a")] for p in res["paired"]]))
    L.append("")
    return "\n".join(L)


def _jsonable(x):
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if math.isnan(float(x)) else float(x)
    if isinstance(x, np.integer):
        return int(x)
    return x


def effective_budgets(log) -> dict:
    """The limits a run actually used: eval-level options (inspect eval --message-limit ...) override the task's BUDGETS,
    and Inspect copies the task's values into eval.config when no option is given, so the config holds the limits in force
    (the task metadata keeps the task's own constants)."""
    task = (log.eval.metadata or {}).get("budgets") or {}
    cfg = log.eval.config
    eff = {k: getattr(cfg, k, None) for k in ("message_limit", "token_limit", "time_limit")}
    return {k: (v if v is not None else task.get(k)) for k, v in eff.items()}


def main() -> None:
    ap = argparse.ArgumentParser(description="Results tables with bootstrap CIs for EvidenceAgentBench logs.")
    ap.add_argument("--logs", required=True, help="directory with .eval logs (one or more models)")
    ap.add_argument("--out", required=True, help="output prefix, e.g. results/pilot (writes <prefix>.md and <prefix>.json)")
    ap.add_argument("--items", default="data/items.json")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--mdd", type=float, default=0.07, help="paired minimal detectable difference below which models are not ranked")
    ap.add_argument("--include-incomplete", action="store_true")
    args = ap.parse_args()
    items = load_items(args.items)
    logs = read_logs(args.logs, include_incomplete=args.include_incomplete)
    rows = rows_from_logs(logs, items)
    if not rows:
        sys.exit("no samples found")
    res = build(rows, logs, items, args.n_boot, args.seed, args.mdd)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    md_path, json_path = out.with_suffix(".md"), out.with_suffix(".json")
    md_path.write_text(render_md(res, args.logs), encoding="utf-8")
    json_path.write_text(json.dumps(_jsonable(res), indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {md_path} and {json_path}")
    for m in res["models"]:
        s = res["summaries"][m]
        print(f"  {short_model(m)}: {s['n_items']} items, mean {s['mean_score']:.3f} CI {ci_str(s['ci95'])}, penalty hit rate {s['penalty_hit_rate']:.0%}, "
              f"submitted {s['submitted_rate']:.0%}, limit hits {s['n_limit_hits']}, unparseable {s['n_unparseable']}")
    for p in res["paired"]:
        if p.get("n_common"):
            print(f"  {short_model(p['a'])} minus {short_model(p['b'])}: {p['mean_diff']:+.3f} CI {ci_str(p['ci95'])} on {p['n_common']} items; ranked: {p['ranked']}")


if __name__ == "__main__":
    main()
