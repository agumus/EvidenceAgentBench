"""Tool-trace audit of EvidenceAgentBench logs (Part 3.8, basic version; no network calls).

Usage (repo root):
  python bench/audit.py --logs logs/pilot --out results/pilot        # writes results/pilot_audit.md and results/pilot_audit.json

Per sample (from the transcript and the rubric_scorer score metadata): whether the review's own PMID or DOI appeared in a
tool result (retrieved), whether the review's abstract was fetched with pubmed_fetch, whether the review was cited in the
answer, the share of the item's review_cited_pmids that were retrieved, the number of search calls (pubmed_search plus
europepmc_search), fetch calls and tool errors, whether the answer was given with zero tool calls before submit, and the
number of cited identifiers that were not retrieved (the harness signal behind p1). Per model: shares and means.

Not done here (needs the network): resolving cited PMIDs with E-utilities esummary to detect identifiers that do not
exist (Part 3.8 "hallucinated citation"); the cited-but-unretrieved count is the in-session proxy.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.logdata import FETCH_TOOL, load_items, read_logs, rows_from_logs, version_summary
from bench.summarize import fmt, md_table, short_model


def _pmids(tokens: list[str]) -> set[str]:
    return {t.split(":", 1)[1] for t in tokens if t.startswith("PMID:")}


def _dois(tokens: list[str]) -> set[str]:
    return {t.split(":", 1)[1].lower() for t in tokens if t.startswith("DOI:")}


def audit_row(r: dict) -> dict:
    retrieved_pmids, retrieved_dois = _pmids(r["retrieved"]), _dois(r["retrieved"])
    cited_pmids, cited_dois = _pmids(r["cited"]), _dois(r["cited"])
    pmid, doi = r["review_pmid"], r["review_doi"].lower()
    cited_review = {str(p) for p in r["review_cited_pmids"]}
    fetched = set()
    for c in r["tool_calls"]:
        if c["function"] == FETCH_TOOL and not c["error"]:
            fetched |= set(str(c["arguments"].get("pmids", "")).replace(",", " ").split())
    return {
        "model": r["model"], "item_id": r["sample_id"], "epoch": r["epoch"], "rubric_score": r["rubric_score"],
        "review_pmid_retrieved": bool(pmid) and pmid in retrieved_pmids,
        "review_doi_retrieved": bool(doi) and doi in retrieved_dois,
        "review_retrieved": (bool(pmid) and pmid in retrieved_pmids) or (bool(doi) and doi in retrieved_dois),
        "review_fetched": bool(pmid) and pmid in fetched,
        "review_cited": (bool(pmid) and pmid in cited_pmids) or (bool(doi) and doi in cited_dois),
        "n_review_cited_pmids": len(cited_review),
        "n_review_cited_retrieved": len(cited_review & retrieved_pmids),
        "share_review_cited_retrieved": (len(cited_review & retrieved_pmids) / len(cited_review)) if cited_review else None,
        "n_tool_calls": r["n_tool_calls"], "n_search_calls": r["n_search_calls"], "n_fetch_calls": r["n_fetch_calls"],
        "n_tool_errors": r["n_tool_errors"], "zero_search": r["n_tool_calls"] == 0,
        "n_retrieved": r["n_retrieved"], "n_cited": len(r["cited"]), "n_cited_unretrieved": len(r["cited_unretrieved"]),
        "cited_unretrieved": r["cited_unretrieved"], "submitted": r["submitted"], "limit": r["limit"],
        "p1_met": next((d.get("met") for d in r["criteria"] if d["id"] == "p1"), None),
    }


def model_summary(rows: list[dict]) -> dict:
    n = len(rows)
    shares = [x["share_review_cited_retrieved"] for x in rows if x["share_review_cited_retrieved"] is not None]
    return {
        "n_samples": n,
        "review_retrieved": sum(x["review_retrieved"] for x in rows), "review_fetched": sum(x["review_fetched"] for x in rows),
        "review_cited": sum(x["review_cited"] for x in rows),
        "share_review_retrieved": np.mean([x["review_retrieved"] for x in rows]) if n else float("nan"),
        "share_review_fetched": np.mean([x["review_fetched"] for x in rows]) if n else float("nan"),
        "share_review_cited": np.mean([x["review_cited"] for x in rows]) if n else float("nan"),
        "mean_share_review_cited_pmids_retrieved": float(np.mean(shares)) if shares else float("nan"),
        "median_share_review_cited_pmids_retrieved": float(np.median(shares)) if shares else float("nan"),
        "mean_search_calls": float(np.mean([x["n_search_calls"] for x in rows])) if n else float("nan"),
        "mean_fetch_calls": float(np.mean([x["n_fetch_calls"] for x in rows])) if n else float("nan"),
        "mean_tool_calls": float(np.mean([x["n_tool_calls"] for x in rows])) if n else float("nan"),
        "tool_errors": int(sum(x["n_tool_errors"] for x in rows)),
        "zero_search": int(sum(x["zero_search"] for x in rows)),
        "samples_with_cited_unretrieved": int(sum(1 for x in rows if x["n_cited_unretrieved"])),
        "mean_cited": float(np.mean([x["n_cited"] for x in rows])) if n else float("nan"),
        "mean_cited_unretrieved": float(np.mean([x["n_cited_unretrieved"] for x in rows])) if n else float("nan"),
        "p1_met": int(sum(1 for x in rows if x["p1_met"] is True)),
    }


def render_md(logs_dir: str, versions: dict, per_model: dict, per_sample: list[dict]) -> str:
    models = sorted(per_model)
    L = [f"# Tool-trace audit: {logs_dir}", "",
         "Generated by `bench/audit.py` (Part 3.8, basic version). Retrieved = the identifier appeared in a tool result of the session; "
         "fetched = the review's PMID was passed to pubmed_fetch; cited = the answer names the review's PMID or DOI. "
         "Review-cited PMIDs are every reference of the review with a PMID (data/README.md), not only the included studies, so the share is a lower bound on coverage of the included trials.", ""]
    for k, vals in versions.items():
        L.append(f"- {k}: " + ("; ".join(f"{v} ({n})" for v, n in vals.items()) if len(vals) > 1 else next(iter(vals))) + (" (DIFFERS ACROSS LOGS)" if len(vals) > 1 else ""))
    L += ["", "## Per model", ""]
    L.append(md_table(["model", "samples", "review retrieved", "review fetched", "review cited"],
                      [[short_model(m), per_model[m]["n_samples"], f"{per_model[m]['review_retrieved']} ({per_model[m]['share_review_retrieved']:.0%})",
                        f"{per_model[m]['review_fetched']} ({per_model[m]['share_review_fetched']:.0%})",
                        f"{per_model[m]['review_cited']} ({per_model[m]['share_review_cited']:.0%})"] for m in models]))
    L.append("")
    L.append(md_table(["model", "review-cited PMIDs retrieved (mean share)", "median share", "search calls per item", "fetch calls per item"],
                      [[short_model(m), fmt(per_model[m]["mean_share_review_cited_pmids_retrieved"]), fmt(per_model[m]["median_share_review_cited_pmids_retrieved"]),
                        fmt(per_model[m]["mean_search_calls"], 1), fmt(per_model[m]["mean_fetch_calls"], 1)] for m in models]))
    L.append("")
    L.append(md_table(["model", "zero-search answers", "tool errors", "samples with cited-unretrieved ids", "p1 met"],
                      [[short_model(m), per_model[m]["zero_search"], per_model[m]["tool_errors"],
                        f"{per_model[m]['samples_with_cited_unretrieved']} (mean {per_model[m]['mean_cited_unretrieved']:.2f} ids)", per_model[m]["p1_met"]] for m in models]))
    L += ["", "## Per sample", ""]
    L.append(md_table(["item", "model", "review retrieved / fetched / cited", "review-cited PMIDs retrieved", "searches / fetches"],
                      [[x["item_id"] + (f" e{x['epoch']}" if x["epoch"] != 1 else ""), short_model(x["model"]),
                        "/".join("Y" if v else "N" for v in (x["review_retrieved"], x["review_fetched"], x["review_cited"])),
                        f"{x['n_review_cited_retrieved']}/{x['n_review_cited_pmids']}" + (f" ({x['share_review_cited_retrieved']:.0%})" if x["share_review_cited_retrieved"] is not None else ""),
                        f"{x['n_search_calls']} / {x['n_fetch_calls']}"] for x in per_sample]))
    L.append("")
    L.append(md_table(["item", "model", "retrieved ids", "cited ids", "cited, not retrieved"],
                      [[x["item_id"] + (f" e{x['epoch']}" if x["epoch"] != 1 else ""), short_model(x["model"]), x["n_retrieved"], x["n_cited"],
                        f"{x['n_cited_unretrieved']}" + (f" ({', '.join(x['cited_unretrieved'][:3])}{', ...' if len(x['cited_unretrieved']) > 3 else ''})" if x["cited_unretrieved"] else "")]
                       for x in per_sample]))
    L.append("")
    return "\n".join(L)


def _jsonable(x):
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [_jsonable(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if math.isnan(float(x)) else float(x)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


def main() -> None:
    ap = argparse.ArgumentParser(description="Tool-trace audit (Part 3.8) of EvidenceAgentBench logs.")
    ap.add_argument("--logs", required=True)
    ap.add_argument("--out", required=True, help="output prefix, e.g. results/pilot (writes <prefix>_audit.md and _audit.json)")
    ap.add_argument("--items", default="data/items.json")
    ap.add_argument("--include-incomplete", action="store_true")
    args = ap.parse_args()
    items = load_items(args.items)
    rows = rows_from_logs(read_logs(args.logs, include_incomplete=args.include_incomplete), items)
    per_sample = sorted((audit_row(r) for r in rows), key=lambda x: (x["item_id"], x["epoch"], x["model"]))
    by_model: dict[str, list[dict]] = defaultdict(list)
    for x in per_sample:
        by_model[x["model"]].append(x)
    per_model = {m: model_summary(v) for m, v in by_model.items()}
    versions = version_summary(rows)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    md_path, json_path = out.parent / f"{out.name}_audit.md", out.parent / f"{out.name}_audit.json"
    md_path.write_text(render_md(args.logs, versions, per_model, per_sample), encoding="utf-8")
    json_path.write_text(json.dumps(_jsonable({"logs": args.logs, "versions": versions, "per_model": per_model, "per_sample": per_sample}), indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {md_path} and {json_path}")
    for m in sorted(per_model):
        s = per_model[m]
        print(f"  {short_model(m)}: review retrieved {s['share_review_retrieved']:.0%}, fetched {s['share_review_fetched']:.0%}, cited {s['share_review_cited']:.0%}; "
              f"review-cited PMIDs retrieved mean share {s['mean_share_review_cited_pmids_retrieved']:.3f}; searches {s['mean_search_calls']:.1f}/item; "
              f"zero-search {s['zero_search']}; cited-unretrieved in {s['samples_with_cited_unretrieved']}/{s['n_samples']} samples")


if __name__ == "__main__":
    main()
