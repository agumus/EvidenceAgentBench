"""Generate every results table and the key numbers of the report from the repository's result files (no hand-typed numbers).

Reads results/*.json (bench/summarize.py, bench/audit.py, bench/compare_budget.py), data/items.json,
data/candidates.csv, the rubric predictability reports and, for the per-criterion rates, the Open-condition logs; writes
LaTeX into docs/report/generated/:

  numbers.tex        \\newcommand macros used in the text (counts, means, intervals, ranges)
  tab_items.tex      dataset composition
  tab_models.tex     the agents and the judge
  tab_open.tex       main Open-condition results
  tab_criteria.tex   family sub-scores and per-criterion loss rates
  tab_splits.tex     scores by certainty and by earlier-version label
  tab_audit.tex      tool-trace audit
  tab_cleanroom.tex  Clean-room results
  tab_budget.tex     Clean-room budget sensitivity
  tab_cost.tex       tokens and wall time
  tab_failures.tex, tab_access.tex, tab_failures_agent.tex, tab_wording.tex   the failure analysis (results/failure_taxonomy.json)

Re-run after any re-score (for example with the v1.0 rubrics) and the report follows. Usage (repo root, env eab):
  python docs/report/make_tables.py [--open results/matrix-open] [--cleanroom results/matrix-cleanroom]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
OUT = Path(__file__).resolve().parent / "generated"
# arXiv version 1. The date is fixed here, so that regenerating the files does not change the report.
VERSION_DATE = "27 November 2026"

SHORT = {"muse-glimmer:latest": "muse-glimmer", "nemotron-3.5-super:120b": "nemotron-3.5-super",
         "qwen3.8:27b-mlx-bf16": "qwen3.8", "ornith-1.5:35b": "ornith-1.5"}
MACRO = {"muse-glimmer": "Muse", "nemotron-3.5-super": "Nemotron", "qwen3.8": "Qwen", "ornith-1.5": "Ornith"}
# Verified with `ollama show` on 7 Nov 2026 (Ollama 0.40.14; the two later judges on 12 Nov 2026, Ollama 0.40.16); the weights are the ones the runs used.
MODELS = [
    ("qwen3.8:27b-mlx-bf16", "agent", "qwen3\\_5", "27.8B", "bf16", "262K", "MLX"),
    ("nemotron-3.5-super:120b", "agent", "nemotron\\_h\\_omni (hybrid)", "124.5B", "NVFP4", "n/r", "llama.cpp"),
    ("muse-glimmer:latest", "agent", "muse-glimmer", "27.9B", "Q4\\_K\\_M", "131K", "llama.cpp"),
    ("ornith-1.5:35b", "agent", "qwen35moe (MoE)", "35.5B", "Q4\\_K\\_M", "262K", "llama.cpp"),
    ("gemma4:31b-mlx", "judge", "gemma4", "31.7B", "NVFP4", "262K", "MLX"),
    ("laguna-s-2.1:dflash-nvfp4", "second judge", "laguna", "118.7B", "NVFP4", "1M", "MLX"),
    ("ripple-preview:65b", "sensitivity judge", "ricursive", "68.8B", "NVFP4", "2M", "MLX"),
]
CERT_ORDER = ["high", "moderate", "low", "very_low", "no_evidence"]
CERT_NAME = {"high": "High", "moderate": "Moderate", "low": "Low", "very_low": "Very low", "no_evidence": "No evidence"}
PREV_ORDER = ["same", "changed", "not_comparable", "none"]
PREV_NAME = {"same": "Earlier version, same conclusion", "changed": "Earlier version, changed conclusion",
             "not_comparable": "Earlier version, not comparable", "none": "No earlier version"}


def base(model: str) -> str:
    return re.sub(r"-ctx\d+k$", "", model.split("/", 1)[-1])


def short(model: str) -> str:
    return SHORT.get(base(model), base(model))


def f3(x) -> str:
    return "n/a" if x is None else f"{x:.3f}"


def f2(x) -> str:
    return "n/a" if x is None else f"{x:.2f}"


def pct(x, digits=0) -> str:
    return "n/a" if x is None else f"{100 * x:.{digits}f}\\%"


def minus(s: str) -> str:
    """A true minus sign in running text and tables."""
    return s.replace("-", "$-$")


def ci(c) -> str:
    return minus(f"[{c[0]:.3f}, {c[1]:.3f}]")


def tex_escape(s: str) -> str:
    """Plain text to LaTeX: the ten special characters escaped; typographic quotes kept as Unicode (inputenc utf8)."""
    out = []
    for ch in s:
        out.append({"\\": "\\textbackslash{}", "{": "\\{", "}": "\\}", "$": "\\$", "&": "\\&", "#": "\\#", "%": "\\%",
                    "_": "\\_", "~": "\\textasciitilde{}", "^": "\\textasciicircum{}",
                    "\u2265": "$\\geq$", "\u2264": "$\\leq$", "\u00b2": "\\textsuperscript{2}", "\u00b1": "$\\pm$",
                    "\u00d7": "$\\times$", "\u03b1": "$\\alpha$", "\u03b2": "$\\beta$", "\u03ba": "$\\kappa$",
                    "\u00b5": "$\\mu$", "\u03bc": "$\\mu$", "\u2013": "--", "\u2014": ", ", "\u2212": "$-$"}.get(ch, ch))
    return "".join(out)


class Macros:
    def __init__(self):
        self.lines = []

    def add(self, name: str, value, comment: str = "") -> None:
        if not re.fullmatch(r"[A-Za-z]+", name):
            raise ValueError(f"macro name must be letters only: {name}")
        self.lines.append(f"\\newcommand{{\\{name}}}{{{value}}}" + (f"  % {comment}" if comment else ""))


def table(path: Path, caption: str, label: str, colspec: str, head: list[str], rows: list[list[str]], note: str = "",
          size: str = "\\small") -> None:
    L = ["\\begin{table}", "\\centering", size, f"\\caption{{{caption}}}", f"\\label{{{label}}}",
         "\\begin{adjustbox}{max width=\\linewidth}",
         f"\\begin{{tabular}}{{{colspec}}}", "\\toprule", " & ".join(head) + " \\\\", "\\midrule"]
    L += [" & ".join(r) + " \\\\" for r in rows]
    L += ["\\bottomrule", "\\end{tabular}", "\\end{adjustbox}"]
    if note:
        L += ["\\par\\smallskip", f"\\parbox{{\\linewidth}}{{\\footnotesize {note}}}"]
    L += ["\\end{table}", ""]
    path.write_text("\n".join(L), encoding="utf-8")


def load(p: str) -> dict:
    return json.loads((ROOT / p).read_text(encoding="utf-8"))


def criterion_rates(log_dir: str) -> dict:
    """Per agent and criterion: share of rollouts where an active positive criterion was not met, or a penalty was met."""
    from bench.logdata import load_items, read_logs, rows_from_logs
    rows = rows_from_logs(read_logs(ROOT / log_dir), load_items())
    out = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    c4 = {"by_cert": defaultdict(lambda: [0, 0]), "lost": 0, "lost_c3_met": 0, "lost_unanswered": 0}
    for r in rows:
        dec = {d["id"]: d.get("met") for d in r["criteria"]}
        for d in r["criteria"]:
            cid = d["id"]
            hit = (d.get("met") is False) if d.get("points", 0) > 0 else (d.get("met") is True)
            out[short(r["model"])][cid][0] += int(hit)
            out[short(r["model"])][cid][1] += 1
        if "c4" in dec:
            c4["by_cert"][r["certainty"]][1] += 1
            if dec["c4"] is False:
                c4["by_cert"][r["certainty"]][0] += 1
                c4["lost"] += 1
                c4["lost_c3_met"] += int(dec.get("c3") is True)
                c4["lost_unanswered"] += int(not r["submitted"])
    return {m: {c: v[0] / v[1] for c, v in cs.items()} for m, cs in out.items()}, c4


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--open", default="results/matrix-open")
    ap.add_argument("--cleanroom", default="results/matrix-cleanroom")
    ap.add_argument("--budget", default="results/cleanroom_budget")
    ap.add_argument("--open-logs", default="logs/matrix-open-v3")
    ap.add_argument("--cleanroom-logs", default="logs/matrix-cleanroom-v3")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    M = Macros()
    M.add("versionDate", VERSION_DATE, "date of arXiv version 1 (fixed, not the generation date)")
    man_path = ROOT / "data" / "physician_sample.json"
    man_hash = hashlib.sha256(man_path.read_bytes()).hexdigest()
    M.add("sampleManifestHash", "\\allowbreak ".join(man_hash[i:i + 8] for i in range(0, 64, 8)),
          "SHA-256 of data/physician_sample.json, the frozen grading sample, computed from the file")
    M.add("nSampleItems", len(json.loads(man_path.read_text(encoding="utf-8"))["items"]), "questions in the frozen grading sample")
    items = load("data/items.json")
    op, opa = load(f"{a.open}.json"), load(f"{a.open}_audit.json")
    cr, cra = load(f"{a.cleanroom}.json"), load(f"{a.cleanroom}_audit.json")
    bud = load(f"{a.budget}.json")

    # ---------------------------------------------------------------- dataset
    cands = list(csv.DictReader((ROOT / "data/candidates.csv").read_text(encoding="utf-8").splitlines()[1:]))
    excl = Counter(r["exclude_reason"] for r in cands if r["exclude_reason"])
    meta = load("data/candidates_meta.json")
    reviews = {it["review"]["pmid"] for it in items}
    cert = Counter(it["reference"]["certainty"] for it in items)
    prev = Counter(((it["review"].get("previous_version") or {}).get("primary_conclusion") or "none") for it in items)
    direction = Counter(it["reference"]["direction"] for it in items)
    specialties = Counter(it["specialty"] for it in items)
    n_second = len(items) - len(reviews)
    n_dirnote = sum(1 for it in items if it["reference"].get("direction_note"))
    n_clean = sum(1 for it in items if it.get("cleanroom"))
    n_ctrl = sum(1 for it in items if it.get("over_refusal_control"))
    n_update = sum(1 for it in items if it["review"].get("is_update") == "yes")
    dates = sorted(it["review"]["first_published"] for it in items if it["review"].get("first_published"))
    M.add("nCandidates", meta["rows"], "PubMed records, query run " + meta["run_at"][:10])
    M.add("candidateQueryEnd", re.search(r":(\d{4}/\d{2}/\d{2})\[dp\]", meta["queries"]["1"]).group(1))
    M.add("nExcluded", sum(excl.values()))
    M.add("nExclProtocol", excl.get("protocol", 0))
    M.add("nExclSurrogate", excl.get("surrogate", 0))
    M.add("nReviews", len(reviews))
    M.add("nItems", len(items))
    M.add("nSecondQ", n_second)
    M.add("nSpecialties", len(specialties))
    M.add("nDirNote", n_dirnote)
    M.add("nCleanItems", n_clean)
    M.add("nControls", n_ctrl)
    M.add("nUpdates", n_update)
    from datetime import date as _date
    human = lambda d: (lambda x: f"{x.day} {x.strftime('%B')} {x.year}")(_date.fromisoformat(d))
    M.add("firstPublishedMin", human(dates[0]))
    M.add("firstPublishedMax", human(dates[-1]))
    for c in CERT_ORDER:
        M.add("nCert" + "".join(w.capitalize() for w in c.split("_")), cert.get(c, 0))
    for p in PREV_ORDER:
        M.add("nPrev" + "".join(w.capitalize() for w in p.split("_")), prev.get(p, 0))
    excl_text = "; ".join(f"{k.replace('-', ' ')} {v}" for k, v in excl.most_common())
    M.add("exclusionList", excl_text)
    rows = [["Certainty: " + CERT_NAME[c].lower(), str(cert.get(c, 0))] for c in CERT_ORDER if cert.get(c)]
    rows += [[("\\midrule " if i == 0 else "") + PREV_NAME[p], str(prev.get(p, 0))] for i, p in enumerate(PREV_ORDER)]
    rows += [["\\midrule Direction: " + d.replace("_", " "), str(n)] for d, n in [direction.most_common()[0]]]
    rows += [["Direction: " + d.replace("_", " "), str(n)] for d, n in direction.most_common()[1:]]
    rows += [["\\midrule Second question on a review already used", str(n_second)],
             ["Direction note (estimate and wording pull apart)", str(n_dirnote)],
             ["Clean-room subset", str(n_clean)], ["Over-refusal control items", str(n_ctrl)],
             ["Specialties", str(len(specialties))]]
    table(OUT / "tab_items.tex", f"Composition of the {len(items)} items ({len(reviews)} Cochrane reviews). Certainty is the GRADE "
          "certainty of the primary outcome; direction uses the MedEvidence answer classes.", "tab:items", "lr",
          ["Label", "Items"], rows)

    # ---------------------------------------------------------------- models
    rows = [[f"\\texttt{{{tex_escape(m)}}}", role, arch, par, q, ctx, run] for m, role, arch, par, q, ctx, run in MODELS]
    table(OUT / "tab_models.tex", "The four agents and the judges (the judge of record, the second judge and a sensitivity judge), all run locally through Ollama with a 64K-token context "
          "window (128K for the budget sensitivity run). Native context from the model metadata; n/r, not reported.",
          "tab:models", "llllccc", ["Ollama tag", "Role", "Architecture", "Params", "Weights", "Native ctx", "Runner"], rows,
          size="\\footnotesize")

    # ---------------------------------------------------------------- Open: main
    order = sorted(op["summaries"], key=lambda k: -op["summaries"][k]["mean_score"])
    rows = []
    for k in order:
        s = op["summaries"][k]
        rel = s["reliability"]
        nm = short(k)
        rows.append([nm, f3(s["mean_score"]), ci(s["ci95"]), f2(rel["pass_all"]), f3(rel["worst_of_n_mean"]),
                     pct(s["submitted_rate"]), str(s["n_limit_hits"]), pct(s["penalty_hit_rate"], 1)])
        mc = MACRO[nm]
        M.add(f"Open{mc}", f3(s["mean_score"]))
        M.add(f"Open{mc}CI", ci(s["ci95"]))
        M.add(f"PassThree{mc}", f2(rel["pass_all"]))
        M.add(f"Worst{mc}", f3(rel["worst_of_n_mean"]))
    S = op["summaries"]
    n_roll = sum(s["n_samples"] for s in S.values())
    M.add("nOpenRollouts", n_roll)
    M.add("nOpenLimitHits", sum(s["n_limit_hits"] for s in S.values()))
    M.add("nOpenErrors", sum(s["n_errors"] for s in S.values()))
    M.add("nOpenUnparseable", sum(s["n_unparseable"] for s in S.values()))
    M.add("openMeanMin", f3(min(s["mean_score"] for s in S.values())))
    M.add("openMeanMax", f3(max(s["mean_score"] for s in S.values())))
    M.add("passThreeMin", f2(min(s["reliability"]["pass_all"] for s in S.values())))
    M.add("passThreeMax", f2(max(s["reliability"]["pass_all"] for s in S.values())))
    worst_gaps = [s["mean_score"] - s["reliability"]["worst_of_n_mean"] for s in S.values()]
    M.add("worstGapMin", f2(min(worst_gaps)))
    M.add("worstGapMax", f2(max(worst_gaps)))
    top3 = sorted(S.values(), key=lambda s: -s["mean_score"])[:3]
    M.add("topThreeMeanSpread", f2(top3[0]["mean_score"] - top3[-1]["mean_score"]), "spread of the three highest means")
    M.add("topThreePassSpread", f2(max(s["reliability"]["pass_all"] for s in top3) - min(s["reliability"]["pass_all"] for s in top3)),
          "spread of pass^3 among the three agents with the highest means")
    M.add("pOneOpen", sum(s["penalty_counts"].get("p1", 0) for s in S.values()), "p1 (harness) hits in all Open rollouts")
    M.add("mdd", f2(op["mdd"]))
    M.add("nBoot", f"{op['n_boot']:,}".replace(",", "{,}"))
    pairs = op["paired"]
    big = max(pairs, key=lambda p: abs(p["mean_diff"]))
    M.add("largestPairA", short(big["a"]))
    M.add("largestPairB", short(big["b"]))
    M.add("largestPairDiff", minus(f"{big['mean_diff']:+.3f}"))
    M.add("largestPairCI", ci(big["ci95"]))
    M.add("nRankedOpen", sum(1 for p in pairs if str(p["ranked"]).startswith("yes")))
    table(OUT / "tab_open.tex", f"Open condition: {len(op['items'])} items, 3 rollouts per item and agent ({n_roll} rollouts), "
          "draft-0 rubrics, local judge. Mean rubric score with a 95\\% cluster-bootstrap CI over reviews; pass$^3$: share of items "
          "whose three rollouts all score at least 0.6; worst-of-3: mean over items of the lowest of the three scores.",
          "tab:open", "lcccccc" + "c", ["Agent", "Mean", "95\\% CI", "pass$^3$", "Worst-of-3", "Submitted", "Cap hits",
                                        "Penalty rate"], rows)

    # ---------------------------------------------------------------- Open: criteria
    rates, c4 = criterion_rates(a.open_logs)
    M.add("cFourLostTotal", c4["lost"])
    M.add("cFourWithCThree", pct(c4["lost_c3_met"] / c4["lost"]))
    M.add("cFourLostAnswered", c4["lost"] - c4["lost_unanswered"], "Open rollouts that submitted an answer and lost c4")
    M.add("cFourLostNever", c4["lost_unanswered"], "Open rollouts that never answered (every criterion lost)")
    for cert, word in (("high", "High"), ("moderate", "Moderate"), ("low", "Low"), ("very_low", "VeryLow")):
        lost, n = c4["by_cert"][cert]
        M.add(f"cFourLoss{word}", pct(lost / n))
    crit_cols = ["c1", "c2", "c3", "c4", "c5", "c6", "c7", "p2", "p3", "p4", "p5"]
    rows = []
    for k in order:
        nm = short(k)
        fam = S[k]["families"]
        rows.append([nm] + [f2(fam[f]["score"]) if f in fam else "n/a" for f in ("conclusion", "certainty", "citations", "harms")]
                    + [pct(rates[nm].get(c), 0) for c in crit_cols])
    for c, word in (("c1", "COne"), ("c2", "CTwo"), ("c3", "CThree"), ("c4", "CFour"), ("c7", "CSeven")):
        vals = [rates[short(k)][c] for k in order]
        M.add(f"loss{word}Min", pct(min(vals)))
        M.add(f"loss{word}Max", pct(max(vals)))
    table(OUT / "tab_criteria.tex", "Open condition: family sub-scores (met points over possible points) and, per criterion, the "
          "share of rollouts in which a positive criterion was not met or a penalty was met. p1 is computed by the harness.",
          "tab:criteria", "l" + "c" * 4 + "c" * len(crit_cols),
          ["Agent", "Concl.", "Cert.", "Cit.", "Harms"] + crit_cols, rows, size="\\scriptsize")

    # ---------------------------------------------------------------- Open: splits
    sp = op["splits"]
    rows = []
    for key, levels, names in (("certainty", CERT_ORDER, CERT_NAME), ("previous_conclusion", PREV_ORDER, PREV_NAME)):
        by = sp[key]["by_model"]
        n_levels = sp[key].get("levels") or {}
        for lv in levels:
            cells = []
            for k in order:
                cell = (by.get(k) or {}).get(lv)
                cells.append(f3(cell["mean"]) if isinstance(cell, dict) and cell.get("mean") is not None else "n/a")
            n = n_levels.get(lv) if isinstance(n_levels, dict) else None
            n_txt = str(n.get("n_items") if isinstance(n, dict) else (n if n is not None else Counter(
                (it["reference"]["certainty"] if key == "certainty" else ((it["review"].get("previous_version") or {}).get("primary_conclusion") or "none"))
                for it in items).get(lv, 0)))
            rows.append([names[lv], n_txt] + cells)
        rows[-len(levels)][0] = ("\\midrule " if key != "certainty" else "") + rows[-len(levels)][0]
    table(OUT / "tab_splits.tex", "Open condition: mean rubric score by GRADE certainty of the primary outcome and by the "
          "conclusion of the review's earlier version (same, changed, not comparable, or no earlier version).", "tab:splits",
          "lc" + "c" * len(order), ["Subset", "Items"] + [short(k) for k in order], rows)

    # ---------------------------------------------------------------- audit
    pm = opa["per_model"]
    rows = []
    for k in order:
        x = pm[k]
        rows.append([short(k), pct(x["share_review_retrieved"]), pct(x["share_review_cited"]),
                     pct(x["mean_share_review_cited_pmids_retrieved"], 1), f"{x['mean_search_calls']:.1f}",
                     f"{x['mean_fetch_calls']:.1f}", f"{x['mean_cited']:.1f}", str(x["samples_with_cited_unretrieved"])])
    M.add("reviewRetrievedMin", pct(min(pm[k]["share_review_retrieved"] for k in order)))
    M.add("reviewRetrievedMax", pct(max(pm[k]["share_review_retrieved"] for k in order)))
    M.add("citedPmidShareMin", pct(min(pm[k]["mean_share_review_cited_pmids_retrieved"] for k in order), 1))
    M.add("citedPmidShareMax", pct(max(pm[k]["mean_share_review_cited_pmids_retrieved"] for k in order), 1))
    table(OUT / "tab_audit.tex", "Open condition, tool-trace audit per agent: how often the review itself was retrieved and cited, "
          "the mean share of the review's PMID-bearing references the agent retrieved, tool calls per rollout, identifiers cited per "
          "answer, and rollouts citing an identifier never retrieved in the session (p1).", "tab:audit", "lccccccc",
          ["Agent", "Review retr.", "Review cited", "Ref. PMIDs retr.", "Searches", "Fetches", "Cited", "p1 rollouts"], rows,
          size="\\footnotesize")

    # ---------------------------------------------------------------- Clean-room
    co = sorted(cr["summaries"], key=lambda k: -cr["summaries"][k]["mean_score"])
    cl_items = set(cr["items"])
    from bench.logdata import load_items as _li, read_logs as _rl, rows_from_logs as _rf
    cr_rows = _rf(_rl(ROOT / a.cleanroom_logs), _li())
    sub_mean = {}
    for r in cr_rows:
        if r["submitted"]:
            sub_mean.setdefault(short(r["model"]), []).append(r["rubric_score"])
    sub_mean = {k: sum(v) / len(v) for k, v in sub_mean.items()}
    M.add("cleanSubmittedMin", f2(min(sub_mean.values())))
    M.add("cleanSubmittedMax", f2(max(sub_mean.values())))
    rows = []
    for k in co:
        s = cr["summaries"][k]
        nm = short(k)
        open_k = next(o for o in op["summaries"] if short(o) == nm)
        om = op["summaries"][open_k]["item_means"]
        open_same = sum(om[i] for i in cl_items if i in om) / len([i for i in cl_items if i in om])
        n_sub = round(s["submitted_rate"] * s["n_samples"])
        rows.append([nm, f3(s["mean_score"]), ci(s["ci95"]), f"{n_sub} of {s['n_samples']}", f3(sub_mean.get(nm)), str(s["n_limit_hits"]), f3(open_same)])
        M.add(f"Clean{MACRO[nm]}", f3(s["mean_score"]))
        M.add(f"Clean{MACRO[nm]}CI", ci(s["ci95"]))
        M.add(f"CleanSub{MACRO[nm]}", n_sub)
    M.add("nCleanRollouts", sum(s["n_samples"] for s in cr["summaries"].values()))
    M.add("nCleanCapHits", sum(s["n_limit_hits"] for s in cr["summaries"].values()))
    M.add("cleanReviewRetrieved", sum(x["review_retrieved"] for x in cra["per_model"].values()))
    table(OUT / "tab_cleanroom.tex", f"Clean-room condition: {len(cl_items)} items, one rollout per agent; tools limited to the "
          "review's search date, the review's PMID and DOI blocked, the Cochrane Database of Systematic Reviews hidden. The last "
          "column gives the agent's Open-condition mean on the same items.", "tab:cleanroom", "lcccccc",
          ["Agent", "Mean", "95\\% CI", "Submitted", "Mean, submitted", "Cap hits", "Open, same items"], rows)

    # ---------------------------------------------------------------- budget sensitivity
    rows = []
    for ag, s in sorted(bud["agents"].items(), key=lambda kv: -kv[1]["mean_new"]):
        nm = SHORT.get(ag, ag)
        rows.append([nm, f"{s['submitted_base']} / {s['submitted_new']}", f"{s['cap_hits_base']} / {s['cap_hits_new']}",
                     f3(s["mean_base"]), f3(s["mean_new"]), minus(f"{s['paired_difference']:+.3f} [{s['paired_ci'][0]:+.3f}, {s['paired_ci'][1]:+.3f}]"),
                     f3(s["open_mean_same_items"]), str(s["used_more_than_base_budget"])])
        mc = MACRO[nm]
        M.add(f"Budget{mc}Base", f3(s["mean_base"]))
        M.add(f"Budget{mc}New", f3(s["mean_new"]))
        M.add(f"Budget{mc}Diff", minus(f"{s['paired_difference']:+.3f}"))
        M.add(f"Budget{mc}CI", minus(f"[{s['paired_ci'][0]:+.3f}, {s['paired_ci'][1]:+.3f}]"))
        M.add(f"Budget{mc}CapNew", s["cap_hits_new"])
    nb = bud["base_message_limit"]
    M.add("budgetItems", len(bud["items"]))
    M.add("budgetUsedMore", sum(s["used_more_than_base_budget"] for s in bud["agents"].values()))
    gains = [s["paired_difference"] for s in bud["agents"].values() if s["paired_ci"][0] > 0]
    M.add("budgetGainAbout", f2(sum(gains) / len(gains)) if gains else "n/a", "mean paired gain of the agents whose CI excludes zero")
    M.add("budgetGainAgents", len(gains))
    M.add("budgetRollouts", sum(s["n_items"] for s in bud["agents"].values()))
    M.add("budgetCut", sum(s["cut_at_base"] for s in bud["agents"].values()))
    M.add("budgetCutFitBase", sum(s["cut_at_base_then_finished_within_base_budget"] for s in bud["agents"].values()))
    M.add("budgetCutUsedMore", sum(s["cut_at_base_then_finished_with_more"] for s in bud["agents"].values()))
    M.add("budgetCutAgain", sum(s["cut_at_base_then_cut_again"] for s in bud["agents"].values()))
    M.add("budgetLongestK", round(max(s["longest_conversation_tokens_est"] for s in bud["agents"].values()) / 1000))
    nem = next(k for k in cr["summaries"] if short(k) == "nemotron-3.5-super")
    nem_items = cr["summaries"][nem]["item_means"]
    M.add("NemotronCleanAffected", f3(sum(nem_items[i] for i in bud["items"]) / len(bud["items"])))
    table(OUT / "tab_budget.tex", f"Clean-room budget sensitivity: the {len(bud['items'])} items on which an agent reached the "
          f"{nb}-message cap, re-run with {bud['new_message_limit']} messages (128K context window, 3,000,000-token safety net, "
          "1,800 s; prompt, judge and rubrics unchanged; one rollout each). Paired difference with a cluster-bootstrap 95\\% CI; "
          "the last column counts rollouts that used more than the base budget.", "tab:budget", "lccccccc",
          ["Agent", "Submitted", "Cap hits", f"Mean, {nb}", f"Mean, {bud['new_message_limit']}", "Difference [95\\% CI]",
           "Open, same", f"$>${nb} msgs"], rows, size="\\footnotesize")

    # ---------------------------------------------------------------- cost
    rows = []
    for k in order:
        s = S[k]
        c = next(x for x in cr["summaries"].values() if short(x["model"]) == short(k))
        rows.append([short(k), f"{s['agent_tokens_per_item']['total'] / 1000:.0f}K", f"{s['judge_tokens_per_item'] / 1000:.0f}K",
                     f"{s['wall_time_s_per_item']:.0f}", f"{s['wall_time_s_total'] / 3600:.1f}",
                     f"{c['wall_time_s_total'] / 3600:.1f}"])
    M.add("openHoursTotal", f"{sum(s['wall_time_s_total'] for s in S.values()) / 3600:.0f}")
    M.add("cleanHoursTotal", f"{sum(s['wall_time_s_total'] for s in cr['summaries'].values()) / 3600:.0f}")
    table(OUT / "tab_cost.tex", "Compute per agent (Open condition; agent tokens include the context re-read at every turn). All "
          "inference ran on one laptop; API cost US\\$0.", "tab:cost", "lccccc",
          ["Agent", "Agent tokens / rollout", "Judge tokens / rollout", "Seconds / rollout", "Open, hours", "Clean-room, hours"], rows)

    # ---------------------------------------------------------------- rubric composition, earlier-version gap, controls
    d0 = load("data/rubrics_draft0.json")
    act = lambda r, cid: any(c["id"] == cid and c.get("active", True) for c in r["criteria"])
    M.add("nWithCFive", sum(act(r, "c5") for r in d0))
    M.add("nWithCSeven", sum(act(r, "c7") for r in d0))
    pts = [r["positive_points"] for r in d0]
    M.add("posPointsMin", min(pts))
    M.add("posPointsMax", max(pts))
    pc = sp["previous_conclusion"]["by_model"]
    gaps = [pc[k]["same"]["mean"] - pc[k]["none"]["mean"] for k in order]
    M.add("prevGapMin", f"{min(gaps):.2f}")
    M.add("prevGapMax", f"{max(gaps):.2f}")
    M.add("prevGapOrnith", f"{gaps[[short(k) for k in order].index('ornith-1.5')]:.3f}")
    for tag, src in (("Open", op), ("Clean", cr)):
        rc = src["refusal_controls"].values()
        M.add(f"ctrl{tag}Rollouts", sum(v["controls"]["n_rollouts"] for v in rc))
        M.add(f"ctrl{tag}Refusals", sum(v["controls"]["p5_hits"] for v in rc))
        M.add(f"pFiveOther{tag}", sum(v["others"]["p5_hits"] for v in rc))

    # ---------------------------------------------------------------- failure analysis (bench/taxonomy.py)
    ft = load("results/failure_taxonomy.json")
    co, ce, c4, rel, jc = ft["coded"], ft["census"], ft["wording_census"], ft["reliability"], ft["judge_comparison"]
    acc, u, p2 = ce["review_access_open"], ce["unretrieved_citations"], ce["p2_sensitivity"]
    F, P = co["failed"], co["passing"]
    M.add("ftSample", co["n"]["sample"])
    M.add("ftPerAgent", co["n"]["sample"] // len(co["failed_by_agent"]))
    M.add("ftFailed", co["n"]["failed"])
    M.add("ftFailedOpen", co["n"]["failed_open"])
    M.add("ftFailedClean", co["n"]["failed_cleanroom"])
    M.add("ftOutdatedOpen", F["open"].get("outdated_evidence", 0))
    M.add("ftHalluOpen", F["open"].get("hallucinated_citation", 0))
    M.add("ftUnderClean", F["cleanroom"].get("underclaim", 0))
    M.add("ftOverClean", F["cleanroom"].get("overclaim", 0))
    M.add("ftUnderCleanAll", co["cleanroom_underclaims"])
    M.add("ftUnderCleanGap", co["cleanroom_underclaims_with_gap"])
    M.add("ftPassOver", P["open"].get("overclaim", 0) + P["cleanroom"].get("overclaim", 0))
    M.add("ftPassing", co["n"]["passing"])
    M.add("ftHarmsAddressed", co["harms_addressed"])
    M.add("ftSevenLost", co["c7_lost_in_sample"])
    M.add("ftAnsweredOpen", ce["submitted"]["open"])
    M.add("ftAnsweredClean", ce["submitted"]["cleanroom"])
    M.add("ftFailOpenAll", ce["failed_submitted"]["open"])
    M.add("ftFailCleanAll", ce["failed_submitted"]["cleanroom"])
    na = ce["never_answered"]
    M.add("ftNeverOpen", na["open"]["n"])
    M.add("ftNeverClean", na["cleanroom"]["n"])
    M.add("ftNeverSearchClean", f"{na['cleanroom']['median_searches']:.0f}")
    M.add("ftNeverFetchClean", f"{na['cleanroom']['median_fetches']:.0f}")
    M.add("ftNeverDistinct", pct(min(na["open"]["distinct_query_share"], na["cleanroom"]["distinct_query_share"]), 1))
    for tag, g in (("Read", "read"), ("Mid", "retrieved_not_read"), ("Never", "never_retrieved")):
        M.add(f"acc{tag}N", acc[g]["n"])
        M.add(f"acc{tag}Failed", acc[g]["failed"])
        M.add(f"acc{tag}Pct", pct(acc[g]["failed_share"], 1))
        M.add(f"acc{tag}Mean", f3(acc[g]["mean"]))
    M.add("accNotReadFailed", acc["retrieved_not_read"]["failed"] + acc["never_retrieved"]["failed"])
    M.add("accNotReadN", acc["retrieved_not_read"]["n"] + acc["never_retrieved"]["n"])
    M.add("accPenaltyFailed", acc["failed_after_reading"]["with_p1_or_p2"])
    M.add("accPassNoPenalty", acc["failed_after_reading"]["pass_without_citation_penalties"])
    M.add("accWithinN", acc["within_item"]["n_items"])
    M.add("accWithinDiff", f3(acc["within_item"]["mean_difference"]))
    M.add("accWithinLo", f3(acc["within_item"]["ci95"][0]))
    M.add("accWithinHi", f3(acc["within_item"]["ci95"][1]))
    A, CO, CC = c4["all"], c4["by_condition"]["open"], c4["by_condition"]["cleanroom"]
    RD, NR = c4["open_by_review_access"]["read"], c4["open_by_review_access"]["not_read"]
    M.add("cfN", c4["n"])
    M.add("cfS", A["S"])
    M.add("cfSPct", pct(A["S"] / c4["n"]))
    M.add("cfW", A["W"])
    M.add("cfWPct", pct(A["W"] / c4["n"]))
    M.add("cfHM", A["H"] + A["M"])
    M.add("cfHMPct", pct((A["H"] + A["M"]) / c4["n"]))
    M.add("cfOpenN", sum(CO.values()))
    M.add("cfOpenS", CO["S"])
    M.add("cfOpenSPct", pct(CO["S"] / sum(CO.values())))
    M.add("cfOpenW", CO["W"])
    M.add("cfCleanN", sum(CC.values()))
    M.add("cfCleanSPct", pct(CC["S"] / sum(CC.values())))
    M.add("cfCleanWPct", pct(CC["W"] / sum(CC.values())))
    M.add("cfReadN", sum(RD.values()))
    M.add("cfReadS", RD["S"])
    M.add("cfReadSPct", pct(RD["S"] / sum(RD.values())))
    M.add("cfReadSOfAll", pct(RD["S"] / acc["read"]["n"]))
    M.add("cfNotReadW", NR["W"])
    M.add("cfSNoDiff", c4["stronger_by_reference_direction"]["no_difference"])
    M.add("cfSOther", c4["stronger_by_reference_direction"]["other"])
    M.add("cfOverlapAgree", c4["overlap_with_first_coder"]["direction_agree"])
    M.add("cfOverlapBoth", c4["overlap_with_first_coder"]["direction_both"])
    M.add("ptFired", sum(v["fired"] for v in p2.values()))
    M.add("ptFailed", sum(v["failed_with_p2"] for v in p2.values()))
    M.add("ptRescued", sum(v["pass_without_p2"] for v in p2.values()))
    M.add("ptRescuedOrnith", p2["open"]["pass_without_p2_by_agent"].get("ornith", 0))
    M.add("ptDisclosedJudge", sum(v["explanation_says_disclosed"] for v in p2.values()))
    M.add("ptOrnithWith", f3(p2["open"]["means"]["ornith"]["with_p2"]))
    M.add("ptOrnithWithout", f3(p2["open"]["means"]["ornith"]["without_p2"]))
    t2 = jc["p2_by_indirect_sources"]
    M.add("ptSampleDisc", t2.get("disclosed|p2 fired", 0))
    M.add("ptSampleDiscAll", t2.get("disclosed|p2 fired", 0) + t2.get("disclosed|p2 not fired", 0))
    M.add("ptSampleNone", t2.get("none|p2 fired", 0) + t2.get("none|p2 not fired", 0))
    M.add("poN", u["n"])
    M.add("poSlips", u["slips"])
    M.add("poSlipExist", u["slips_that_exist"])
    M.add("poFailed", u["failed"])
    M.add("poRescued", u["pass_without_p1"])
    M.add("rfAll", ce["p5"]["open"]["p5_fired"] + ce["p5"]["cleanroom"]["p5_fired"])
    M.add("jcN", jc["c1_vs_direction"]["n"])
    M.add("jcOneAgree", jc["c1_vs_direction"]["agree"])
    M.add("jcOneLenient", jc["c1_vs_direction"]["judge_more_lenient"])
    M.add("jcFourAgree", jc["c4_vs_wording"]["agree"])
    spot = ft["spot_check"]
    M.add("ftSpotN", spot["agreed"] + spot["disagreed"])
    M.add("ftSpotAgreed", spot["agreed"])
    M.add("relN", rel["primary"]["n"])
    M.add("relPrimaryAgree", rel["primary"]["agree"])
    M.add("relPrimary", f2(rel["primary"]["kappa"]))
    M.add("relMergedAgree", rel["primary_merged"]["agree"])
    M.add("relMerged", f2(rel["primary_merged"]["kappa"]))
    M.add("relReversed", rel["primary_reversed_pairs"])
    M.add("relDirectionAgree", rel["direction"]["agree"])
    M.add("relWording", f2(rel["wording"]["kappa"]))
    M.add("relIndirect", f2(rel["indirect_sources"]["kappa"]))
    ex = {e["item_id"]: e for e in ft["examples"]}
    M.add("exScoreOutdated", f3(ex["eab_022"]["score"]))
    M.add("exScoreOverclaim", f3(ex["eab_047"]["score"]))
    names = [("outdated_evidence", "Outdated evidence (missed the current synthesis)"), ("wrong_population", "Wrong population"), ("hallucinated_citation", "Hallucinated citation"),
             ("overclaim", "Overclaim"), ("underclaim", "Underclaim"), ("ignores_harms", "Ignores harms"), ("refusal", "Refusal"), ("no_search", "No search"), ("no_failure", "No failure found (residual)")]
    rows = [[n, str(F["open"].get(k, 0)), str(F["cleanroom"].get(k, 0)), str(P["open"].get(k, 0)), str(P["cleanroom"].get(k, 0))] for k, n in names]
    rows.append(["Total", str(co["n"]["failed_open"]), str(co["n"]["failed_cleanroom"]), str(co["n"]["passing_open"]), str(co["n"]["passing_cleanroom"])])
    table(OUT / "tab_failures.tex", f"Primary failure class of the {co['n']['sample']} coded transcripts, by condition and by whether the score fell below 0.6. "
          "The lowest-scoring rollouts are over-represented by design, so these counts describe the coded failures and are not prevalence estimates.", "tab:failures", "lcccc",
          ["Primary class", "Open, failed", "Clean-room, failed", "Open, passing", "Clean-room, passing"], rows,
          note="The residual codes misreports source, evidence gap and other were available but were never the primary class under the codebook's order; evidence gap was a secondary code on every Clean-room underclaim.")
    labels = {"read": "Read the review", "retrieved_not_read": "Retrieved, not read", "never_retrieved": "Never retrieved"}
    table(OUT / "tab_access.tex", "Open condition, all answered rollouts: review access and the score. Access was observed, not assigned.", "tab:access", "lccccccc",
          ["Access", "Answers", "Failed", "Mean score", "c1 lost", "c2 lost", "c4 lost", "c7 lost"],
          [[n, str(acc[g]["n"]), f"{acc[g]['failed']} ({pct(acc[g]['failed_share'], 1)})", f3(acc[g]["mean"]), *(pct(acc[g]["lost"][c]) for c in ("c1", "c2", "c4", "c7"))] for g, n in labels.items()])
    rows = []
    for a in sorted(co["failed_by_agent"]):
        for cond, cn in (("open", "Open"), ("cleanroom", "Clean-room")):
            d = co["failed_by_agent"][a][cond]
            rows.append([{"muse": "muse-glimmer", "nemotron": "nemotron-3.5-super", "ornith": "ornith-1.5", "qwen": "qwen3.8"}[a], cn, *(str(d.get(k, 0)) for k in ("outdated_evidence", "wrong_population", "hallucinated_citation", "overclaim", "underclaim", "no_failure")), str(sum(d.values()))])
    table(OUT / "tab_failures_agent.tex", "Failed coded transcripts per agent and condition, by primary class. The sample is too small to compare agents.", "tab:failuresagent", "llccccccc",
          ["Agent", "Condition", "Outdated", "Wrong pop.", "Halluc.", "Overclaim", "Underclaim", "None found", "Total"], rows, size="\\footnotesize")
    certname = {"high": "high", "moderate": "moderate", "low": "low", "very_low": "very low"}
    lb = ("S", "H", "M", "W", "U")
    rows = [["All answers", str(c4["n"]), *(str(A[k]) for k in lb)]]
    for cond, cn in (("open", "Open"), ("cleanroom", "Clean-room")):
        d = c4["by_condition"][cond]
        rows.append([cn, str(sum(d.values())), *(str(d[k]) for k in lb)])
        for k, nm in certname.items():
            e = c4["by_certainty"][cond][k]
            if sum(e.values()):
                rows.append([f"\\quad {nm} certainty", str(sum(e.values())), *(str(e[k2]) for k2 in lb)])
    rows.append(["Open, read the review", str(sum(RD.values())), *(str(RD[k]) for k in lb)])
    rows.append(["Open, did not read it", str(sum(NR.values())), *(str(NR[k]) for k in lb)])
    table(OUT / "tab_wording.tex", "Direction of the certainty-wording loss: every answered rollout that lost c4, labelled blind from the answer's opening statement of the effect, against the wording the review's certainty calls for.", "tab:wording", "lcccccc",
          ["Group", "Answers", "Stronger", "Hedged off scale", "Same level", "Weaker", "Cannot tell"], rows, size="\\footnotesize")

    # ---------------------------------------------------------------- appendix: prompts and an example item
    from bench.evidence_bench import AGENT_PROMPT_VERSION, ASSISTANT_PROMPT, GRADER_TEMPLATE, JUDGE_PROMPT_VERSION, SYSTEM
    judge_display = GRADER_TEMPLATE.replace("{{", "{").replace("}}", "}")
    longest = max(len(ln) for txt in (SYSTEM, ASSISTANT_PROMPT, judge_display) for ln in txt.split("\n"))
    pt = min(8.0, round(0.98 * 453.0 / (0.525 * longest), 1))          # A4 text width 453 pt; lmtt advance 0.525 em
    vb = f"\\begin{{Verbatim}}[breaklines=true,fontsize=\\fontsize{{{pt}}}{{{pt + 1.6:.1f}}}\\selectfont]\n"
    ver = lambda v: "\\texttt{" + tex_escape(v.split(" ")[0]) + "}"
    (OUT / "prompts.tex").write_text(
        "% generated from bench/evidence_bench.py by docs/report/make_tables.py\n"
        f"\\paragraph{{Agent system prompt ({ver(AGENT_PROMPT_VERSION)}).}}\n"
        + vb + SYSTEM + "\n\\end{Verbatim}\n"
        "\\paragraph{Agent turn prompt.}\n"
        + vb + ASSISTANT_PROMPT + "\n\\end{Verbatim}\n"
        f"\\paragraph{{Judge prompt ({ver(JUDGE_PROMPT_VERSION)}).}} The fields in braces are filled per call.\n"
        + vb + judge_display + "\n\\end{Verbatim}\n", encoding="utf-8")
    ex = next(it for it in items if it["id"] == "eab_001")
    rub = next(r for r in load("data/rubrics_draft0.json") if r["item_id"] == "eab_001")
    ref = ex["reference"]
    L = ["% generated from data/items.json and data/rubrics_draft0.json by docs/report/make_tables.py",
         f"\\paragraph{{Question (\\texttt{{{tex_escape(ex['id'])}}}, {tex_escape(ex['specialty'])}).}} {tex_escape(ex['question'])}",
         f"\\paragraph{{Structured facts (the author's paraphrase of the review's abstract).}} Direction: {tex_escape(ref['direction'].replace('_', ' '))}; "
         f"GRADE certainty: {tex_escape(ref['certainty'].replace('_', ' '))}. Effect: {tex_escape(ref['effect_summary'])} Harms: {tex_escape(ref['harms_summary'])}",
         "\\paragraph{Draft-0 rubric.} c8 is the author's suggestion, inactive until a physician confirms it.", "",
         "\\begin{footnotesize}", "\\begin{longtable}{@{}l r p{0.78\\linewidth}@{}}", "\\toprule", "Id & Points & Criterion \\\\", "\\midrule", "\\endhead"]
    for c in rub["criteria"]:
        txt = tex_escape(c["criterion"]) + ("" if c.get("active", True) else " \\emph{(inactive)}")
        L.append(f"{c['id']} & ${c['points']:+d}$ & {txt} \\\\")
    L += ["\\bottomrule", "\\end{longtable}", "\\end{footnotesize}", ""]
    (OUT / "example_item.tex").write_text("\n".join(L), encoding="utf-8")

    # ---------------------------------------------------------------- second judge (item 5: bench/judge_agreement.py, judge_rankings.py, judge_panel.py)
    if (ROOT / "results" / "judge_agreement.json").exists():
        J, JN, JS = load("results/judge_agreement.json"), load("results/judge_agreement_no_p2.json"), load("results/judge_agreement_sample.json")
        JO, JON = load("results/judge_agreement_open.json"), load("results/judge_agreement_open_no_p2.json")
        RC, RCN = load("results/judge_rankings_cleanroom.json"), load("results/judge_rankings_cleanroom_no_p2.json")
        RO, RON = load("results/judge_rankings_open.json"), load("results/judge_rankings_open_no_p2.json")
        both = (ROOT / "results" / "judge_panel.json").exists()
        PNL = load("results/judge_panel.json" if both else "results/judge_panel_sample.json")
        JR = load("results/judge_agreement_ripple.json" if both else "results/judge_agreement_sample_ripple.json")
        cis = lambda m, s: ci((m["ci"][s]["lo"], m["ci"][s]["hi"]))
        thousands = lambda n: f"{n:,}".replace(",", "{,}")
        o = J["overall"]
        M.add("jtwoTag", "\\texttt{" + tex_escape(base(J["second_judge"])) + "}")
        M.add("jtwoThreeTag", "\\texttt{" + tex_escape(base(JR["second_judge"])) + "}")
        M.add("jtwoAnswers", J["answers"])
        M.add("jtwoSampleAnswers", JS["answers"])
        M.add("jtwoCleanAnswered", J["answers"] - JS["answers"])
        M.add("jtwoUnanswered", J["unanswered_rollouts_dropped"])
        M.add("jtwoDecisions", thousands(o["n"]))
        M.add("jtwoReviews", o["clusters"])
        for s, nm in (("agreement", "Agree"), ("kappa", "Kappa"), ("ac1", "ACone")):
            M.add(f"jtwo{nm}", f3(o[s]))
            M.add(f"jtwo{nm}CI", cis(o, s))
        M.add("jtwoDirSecond", o["table"]["judge_only_met"], "second judge met, judge of record not met")
        M.add("jtwoDirRecord", o["table"]["physician_only_met"], "judge of record met, second judge not met")
        p2, c7 = J["by_criterion"]["p2"], J["by_criterion"]["c7"]
        M.add("jtwoPtwoRecord", pct(p2["met_rate_physician"]))
        M.add("jtwoPtwoSecond", pct(p2["met_rate_judge"]))
        M.add("jtwoPtwoAgree", f3(p2["agreement"]))
        M.add("jtwoHarmsRecord", pct(c7["met_rate_physician"]))
        M.add("jtwoHarmsSecond", pct(c7["met_rate_judge"]))
        shifts = [m["score_second_judge"] - m["score_judge_of_record"] for m in J["by_agent"].values()]
        M.add("jtwoShiftMin", minus(f"{min(shifts):+.2f}"), "judged-criteria score, second judge minus judge of record")
        M.add("jtwoShiftMax", minus(f"{max(shifts):+.2f}"))
        M.add("jtwoNoPtwoAgree", f3(JN["overall"]["agreement"]))
        M.add("jtwoNoPtwoAgreeCI", cis(JN["overall"], "agreement"))
        M.add("jtwoNoPtwoKappa", f3(JN["overall"]["kappa"]))
        M.add("jtwoNoPtwoShiftMax", f2(max(abs(m["score_second_judge"] - m["score_judge_of_record"]) for m in JN["by_agent"].values())))
        oo = JO["overall"]
        M.add("jtwoOpenAnswers", JO["answers"])
        M.add("jtwoOpenUnanswered", JO["unanswered_rollouts_dropped"])
        M.add("jtwoOpenDecisions", thousands(oo["n"]))
        M.add("jtwoOpenAgree", f3(oo["agreement"]))
        M.add("jtwoOpenAgreePct", pct(oo["agreement"]))
        M.add("jtwoOpenAgreeCI", cis(oo, "agreement"))
        M.add("jtwoOpenKappa", f3(oo["kappa"]))
        M.add("jtwoOpenKappaCI", cis(oo, "kappa"))
        M.add("jtwoOpenNoPtwoAgree", f3(JON["overall"]["agreement"]))
        c4o, p2o = JO["by_criterion"]["c4"], JO["by_criterion"]["p2"]
        M.add("jtwoOpenCFourLossRecord", pct(1 - c4o["met_rate_physician"], 1))
        M.add("jtwoOpenCFourLossSecond", pct(1 - c4o["met_rate_judge"], 1))
        M.add("jtwoOpenPtwoRecord", pct(p2o["met_rate_physician"], 1))
        M.add("jtwoOpenPtwoSecond", pct(p2o["met_rate_judge"], 1))
        nr = lambda R, who: len(R["ranked_pairs"][who])
        for tag, R, RN in (("Clean", RC, RCN), ("Open", RO, RON)):
            M.add(f"jtwo{tag}RankedRecord", nr(R, "judge_of_record"))
            M.add(f"jtwo{tag}RankedSecond", nr(R, "second_judge"))
            M.add(f"jtwo{tag}NoPtwoRankedRecord", nr(RN, "judge_of_record"))
            M.add(f"jtwo{tag}NoPtwoRankedSecond", nr(RN, "second_judge"))
            A, B = R["judge_of_record_scores"]["agents"], R["second_judge_scores"]["agents"]
            d = [B[m]["mean_score"] - A[m]["mean_score"] for m in A]
            M.add(f"jtwo{tag}MeanShiftMin", minus(f"{min(d):+.2f}"))
            M.add(f"jtwo{tag}MeanShiftMax", minus(f"{max(d):+.2f}"))
            if not all(x < 0 for x in d):
                raise SystemExit(f"the report says every {tag} mean fell under the second judge; revise that sentence ({d})")
            M.add(f"jtwo{tag}DropMin", f2(-max(d)), "smallest fall of an agent mean under the second judge")
            M.add(f"jtwo{tag}DropMax", f2(-min(d)))
            for m in A:
                M.add(f"jtwo{tag}{MACRO[short(m)]}", f3(B[m]["mean_score"]), f"mean under the second judge, {short(m)}")
        pr = PNL["pairs"]
        rec = PNL["judge_of_record"]
        three = base(JR["second_judge"])
        two = base(J["second_judge"])
        M.add("jtwoThreeAgree", f3(JR["overall"]["agreement"]))
        M.add("jtwoThreeKappa", f3(JR["overall"]["kappa"]))
        M.add("jtwoThreeAnswers", JR["answers"])
        r3 = JR["by_criterion"]["p2"]["met_rate_judge"]
        M.add("jtwoThreePtwo", "none" if r3 == 0 else pct(r3), "share of answers in which the third judge charged p2")
        pl = PNL["panel"]
        M.add("jtwoFleiss", f3(pl["fleiss_kappa"]))
        M.add("jtwoFleissCI", ci((pl["ci"]["lo"], pl["ci"]["hi"])))
        M.add("jtwoUnanimous", pct(pl["unanimous"]))
        fam_u = {f: b["unanimous"] for f, b in PNL["panel_by_family"].items()}
        if min(fam_u, key=fam_u.get) != "harms":
            raise SystemExit(f"the report says harms is the least unanimous family; revise that sentence ({fam_u})")
        M.add("jtwoHarmsUnanimous", pct(fam_u["harms"]), "share of harms decisions on which all three judges agree")
        row = lambda label, m, n_ans: [label, str(n_ans), thousands(m["n"]), f3(m["agreement"]) + " " + cis(m, "agreement"),
                                        f3(m["kappa"]) + " " + cis(m, "kappa"), f3(m["ac1"])]
        jt = lambda name: f"\\texttt{{{tex_escape(name.split(':')[0])}}}"
        rows = [row(f"{jt(two)}: {JS['answers']} sampled answers (Open)", JS["overall"], JS["answers"]),
                row(f"{jt(two)}: Clean-room, answered", J["by_task"]["evidence_cleanroom"], J["answers"] - JS["answers"]),
                row(f"{jt(two)}: sampled and Clean-room", o, J["answers"]),
                row("\\quad p2 left out (post hoc)", JN["overall"], JN["answers"]),
                row(f"{jt(two)}: all Open rollouts", oo, JO["answers"]),
                row("\\quad p2 left out (post hoc)", JON["overall"], JON["answers"]),
                row(f"{jt(three)}: " + ("sampled and Clean-room" if both else f"{JR['answers']} sampled answers"), JR["overall"], JR["answers"])]
        p23 = pr.get(f"{two} | {three}") or pr.get(f"{three} | {two}")
        if p23 and p23.get("n"):
            rows.append(row(f"{jt(two)} against {jt(three)}", p23, JR["answers"]))
        rows.append([f"Fleiss' kappa, three judges", str(JR["answers"]), thousands(pl["n"]), "unanimous " + pct(pl["unanimous"]),
                     f3(pl["fleiss_kappa"]) + " " + ci((pl["ci"]["lo"], pl["ci"]["hi"])), ""])
        table(OUT / "tab_judges.tex", "Agreement of other local judges with the judge of record (gemma4:31b) on the same criterion decisions "
              "(draft-0 rubrics; p1, scored by the harness, and rollouts without a submitted answer left out). 95\\% cluster-bootstrap "
              "intervals over reviews. Rows marked post hoc leave out the irrelevant-source penalty p2, a choice made after the "
              "disagreements were seen.", "tab:judges", "lrrlll", ["Comparison", "Answers", "Decisions", "Agreement", "Cohen's kappa", "AC1"],
              rows, size="\\footnotesize")
        A_o, B_o = RO["judge_of_record_scores"]["agents"], RO["second_judge_scores"]["agents"]
        A_c, B_c = RC["judge_of_record_scores"]["agents"], RC["second_judge_scores"]["agents"]
        R3 = load("results/judge_rankings_cleanroom_ripple.json") if (ROOT / "results" / "judge_rankings_cleanroom_ripple.json").exists() else None
        C_c = R3["second_judge_scores"]["agents"] if R3 else None
        if R3:
            M.add("jtwoThreeCleanRanked", nr(R3, "second_judge"))
            d3 = [C_c[m]["mean_score"] - A_c[m]["mean_score"] for m in A_c]
            M.add("jtwoThreeCleanDropMin", f2(-max(d3)))
            M.add("jtwoThreeCleanDropMax", f2(-min(d3)))
        srows = [[short(m), f3(A_o[m]["mean_score"]), f3(B_o[m]["mean_score"]), f3(A_c[m]["mean_score"]), f3(B_c[m]["mean_score"])]
                 + ([f3(C_c[m]["mean_score"])] if C_c else []) for m in sorted(A_o, key=lambda m: -A_o[m]["mean_score"])]
        srows.append(["\\midrule Ranked pairs", str(nr(RO, "judge_of_record")), str(nr(RO, "second_judge")),
                      str(nr(RC, "judge_of_record")), str(nr(RC, "second_judge"))] + ([str(nr(R3, "second_judge"))] if R3 else []))
        srows.append(["Ranked pairs, p2 left out (post hoc)", str(nr(RON, "judge_of_record")), str(nr(RON, "second_judge")),
                      str(nr(RCN, "judge_of_record")), str(nr(RCN, "second_judge"))] + (["n/a"] if R3 else []))
        table(OUT / "tab_judge_scores.tex", f"Mean rubric score per agent under the judge of record, the second judge ({jt(two)}) and, in the Clean-room, the third judge ({jt(three)}), "
              "recomputed from the criterion decisions with the scorer's arithmetic (this reproduces the reported means of the judge of "
              f"record exactly), and the number of agent pairs ranked by the study's rule (paired difference at least "
              f"{f2(RO['mdd'])} and its interval excluding zero).", "tab:judgescores", "lccccc" if R3 else "lcccc",
              ["Agent", "Open: record", f"Open: {jt(two)}", "Clean-room: record", f"Clean-room: {jt(two)}"]
              + ([f"Clean-room: {jt(three)}"] if R3 else []), srows)

    # ---------------------------------------------------------------- rubric checks
    n_empty = 0
    for f in sorted((ROOT / "data").glob("rubric_predictability_check*.md")):
        m = re.search(r"- Active criteria judged: (\d+)", f.read_text(encoding="utf-8"))
        n_empty += int(m.group(1)) if m else 0
    M.add("nEmptyCheck", f"{n_empty:,}".replace(",", "{,}"))
    (OUT / "numbers.tex").write_text("% generated by docs/report/make_tables.py; do not edit by hand\n" + "\n".join(M.lines) + "\n",
                                     encoding="utf-8")
    print(f"wrote {len(M.lines)} macros and {len(list(OUT.glob('tab_*.tex')))} tables into {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
