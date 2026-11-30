"""Write data/items_review.md (all items), data/items_review_batch2.md (eab_031 to eab_050 only) and data/items_review_batch3.md
(eab_051 onward: the second questions on reviews already used, T2.11b): readable sheets for the author's (and later the
physician's) review. An item that shares its review with an earlier item says so (the two form one statistical cluster).

Usage: python data/render_review_sheet.py
"""
import csv
import json
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parent
LABEL = {"high": "high", "moderate": "moderate", "low": "low", "very_low": "very low", "no_evidence": "no evidence"}
SCOPE = {"outcome": "stated for this outcome", "review": "stated for the review as a whole", "not_stated": "not stated in the abstract", "none": "none needed"}


def render(items, cand, out, title, source, all_items=None):
    all_items = all_items or items
    first_item = {}  # review PMID -> the earliest item on it
    for it in all_items:
        first_item.setdefault(it["review"]["pmid"], it["id"])
    cert = Counter(LABEL[it["reference"]["certainty"]] for it in items)
    prev = Counter(it["review"].get("previous_version", {}).get("primary_conclusion", "no earlier version") for it in items)
    second = [it for it in items if first_item[it["review"]["pmid"]] != it["id"]]
    lines = [
        f"# {title}",
        "",
        f"{len(items)} items {source} by `render_review_sheet.py`. Reference facts are the author's paraphrase of each review's abstract; "
        "every number and certainty level was checked against the abstract by `validate_items.py`.",
        "",
        "Certainty mix: " + ", ".join(f"{k} {v}" for k, v in cert.most_common()) + ".",
        "",
        "Earlier versions: " + ", ".join(f"{k} {v}" for k, v in prev.most_common()) +
        ". 'same' means the previous version reached the same conclusion on the primary outcome, so a model could answer from memory; "
        "'changed' items can only be answered correctly from the new review; 'not_comparable' means the earlier version did not report this comparison.",
        "",
    ]
    if second:
        lines += [
            f"Second questions: {len(second)} items share their review with an earlier item (" +
            ", ".join(f"{it['id']} with {first_item[it['review']['pmid']]}" for it in second) +
            "). Each such pair is one statistical cluster (`review.pmid`); results must resample by review, not by item. "
            "For a second question, check in addition that the comparison is genuinely separate from the parent item's (another intervention or comparator, "
            "not a secondary outcome of the same comparison) and that the previous_version label was decided for this comparison, not the parent's.",
            "",
        ]
    lines += [
        "**How to review an item.** Is the question fair, clinically sensible and answerable from the literature? Does it avoid hinting at the answer? "
        "Do the reference facts match the review? Note any problem under the item, or tell the assistant.",
        "",
    ]
    for it in items:
        rv, ref, c = it["review"], it["reference"], cand[it["review"]["pmid"]]
        reasons = ", ".join(r.replace("_", " ") for r in ref["downgrade_reasons"]) or "none listed"
        parent = first_item[rv["pmid"]]
        lines += [
            f"## {it['id']} · {it['specialty']} · {LABEL[ref['certainty']]} certainty · {ref['direction'].replace('_', ' ')}",
            "",
            f"**Review:** {c['title']} (PMID {rv['pmid']}; published {rv['first_published']}; search {rv['search_date']}; "
            f"update: {rv['is_update']}; included studies: {rv['n_included_studies'] if rv['n_included_studies'] is not None else 'see note'})",
            "",
        ]
        if parent != it["id"]:
            lines += [f"**Second question** on the review of {parent} (same cluster): {it['intervention']} compared with {it['comparator']}.", ""]
        lines += [
            f"**Question:** {it['question']}",
            "",
            f"- **Effect:** {ref['effect_summary']}",
            f"- **Harms:** {ref['harms_summary']}",
            f"- **Downgrading:** {reasons} ({SCOPE[ref['downgrade_scope']]})",
        ]
        if ref.get("direction_note"):
            lines.append(f"- **Direction note:** {ref['direction_note']}")
        if rv.get("previous_version"):
            pv = rv["previous_version"]
            lines.append(f"- **Earlier version:** {pv['year']} (PMID {pv['pmid']}); conclusion on the primary outcome **{pv['primary_conclusion']}**. {pv['note']}")
        if it.get("notes"):
            lines.append(f"- **Note:** {it['notes']}")
        lines += ["- **Review notes:** ", ""]
    out.write_text("\n".join(lines))
    print(f"wrote data/{out.name} ({len(items)} items)")


def main():
    items = json.loads((DATA / "items.json").read_text())
    with (DATA / "candidates.csv").open() as f:
        f.readline()
        cand = {r["pmid"]: r for r in csv.DictReader(f)}
    render(items, cand, DATA / "items_review.md", "Benchmark items: review sheet", "generated from `items.json`")
    batch2 = [it for it in items if "eab_031" <= it["id"] <= "eab_050"]
    render(batch2, cand, DATA / "items_review_batch2.md", "Benchmark items eab_031 to eab_050 (batch 2, T2.11): review sheet",
           "(batch 2 of `items.json`, built on 23 October 2026 from the 20 reserve drafts) generated", all_items=items)
    batch3 = [it for it in items if it["id"] >= "eab_051"]
    if batch3:
        render(batch3, cand, DATA / "items_review_batch3.md", f"Benchmark items {batch3[0]['id']} to {batch3[-1]['id']} (batch 3, T2.11b): review sheet",
               "(batch 3 of `items.json`, built on 24 October 2026: second questions on reviews already used, each on a separate comparison) generated",
               all_items=items)


if __name__ == "__main__":
    main()
