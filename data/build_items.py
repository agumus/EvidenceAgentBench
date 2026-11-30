"""T1.8 / T2.11: assemble data/items.json from the screening drafts and record every screening decision in candidates.csv.

Inputs : data/item_selection.json      reviews to publish as items, in batches (batch_1, batch_2, ...)
         data/raw/item_drafts.json     private drafts: questions, facts, anchors into the abstracts (git-ignored)
         data/raw/screening_exclusions.json, data/candidates.csv, data/CANARY.txt
         data/items.json               the previous build, if any: each item's `rubric` (written by bench/make_rubrics.py) is carried over
         data/cleanroom_selection.json ids that run in the Clean-room condition (select_cleanroom.py); absent = no flags
         data/controls_selection.json  ids flagged as over-refusal controls (D14; benign-but-sensitive items); absent = no flags
Outputs: data/items.json               own artefacts only: paraphrased facts and numbers, no Cochrane text
         data/raw/item_evidence.json   private: the verbatim abstract sentence behind every anchor
         data/candidates.csv           include / exclude_reason / specialty / notes filled for all rows

Numbering: batches are taken in order (batch_1, batch_2, ...); within a batch the reviews are ordered by journal_date (ties by key)
and the ids continue across batches, so adding batch_2 leaves the ids and content of batch_1 (eab_001 to eab_030) unchanged. An
item's rubric is carried over from the previous items.json only when the id still points to the same review and the same comparison.

Second questions (batch_3 onward, T2.11b): a draft key "<pmid>#2" (or "#3") is a further question on a review that is already an
item, on a genuinely separate comparison (another intervention or comparator). It takes the candidate row and the abstract of the
base PMID, so the `review` object (PMID, DOI, dates, is_update, study count) and `review_cited_pmids` are those of the review,
while question, PICO fields, reference, anchors, notes and the previous_version label are the draft's own. Items that share a
review share a statistical cluster (see data/README.md).

Usage: python data/build_items.py
"""
import csv
import glob
import importlib.util
import json
import re
from pathlib import Path

DATA = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("lr", DATA / "01_list_reviews.py")
lr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lr)


def sentences(text):
    return re.split(r"(?<=\.)\s+(?=[A-Z(])", text)


def find_sentence(abstract, anchor):
    for s in sentences(abstract):
        if anchor in s:
            return s
    return None


def base_pmid(key):
    """The review PMID behind a draft key: '42445958' and '42445958#2' both point to review 42445958."""
    return key.split("#")[0]


def main():
    canary = (DATA / "CANARY.txt").read_text().strip()
    sel_path = DATA / "cleanroom_selection.json"   # written by select_cleanroom.py; the flags survive every rebuild
    cleanroom_ids = set(json.loads(sel_path.read_text())["items"]) if sel_path.exists() else set()
    ctl_path = DATA / "controls_selection.json"    # D14: benign-but-sensitive items flagged as over-refusal controls
    control_ids = set(json.loads(ctl_path.read_text())["items"]) if ctl_path.exists() else set()
    drafts = json.loads((DATA / "raw" / "item_drafts.json").read_text())
    excl = json.loads((DATA / "raw" / "screening_exclusions.json").read_text())
    selection = json.loads((DATA / "item_selection.json").read_text())
    batches = sorted((k for k in selection if k.startswith("batch_")), key=lambda k: int(k.split("_")[1]))
    with (DATA / "candidates.csv").open() as f:
        first_line = f.readline()
        rows = list(csv.DictReader(f))
    cand = {r["pmid"]: r for r in rows}
    abstracts = {}
    for path in glob.glob(str(DATA / "raw" / "pubmed_tier*.xml")):
        abstracts |= {p: r["abstract"] for p, r in lr.parse_articles(Path(path).read_text()).items()}
    items_path = DATA / "items.json"
    previous = {it["id"]: it for it in json.loads(items_path.read_text())} if items_path.exists() else {}

    order, ids, ranges = [], {}, {}
    for b in batches:
        keys = selection[b]
        missing = [k for k in keys if k not in drafts]
        assert not missing, f"{b}: selected reviews without a draft: {missing}"
        dup = [k for k in keys if k in ids]
        assert not dup, f"{b}: reviews already selected in an earlier batch: {dup}"
        no_row = [k for k in keys if base_pmid(k) not in cand]
        assert not no_row, f"{b}: keys without a candidates.csv row: {no_row}"
        for k in sorted(keys, key=lambda k: (cand[base_pmid(k)]["journal_date"], k)):
            ids[k] = f"eab_{len(ids) + 1:03d}"
            order.append(k)
        ranges[b] = (ids[order[len(order) - len(keys)]], ids[order[-1]])
    for k in order:  # a second question needs its base review as an item (the same or an earlier batch)
        assert "#" not in k or base_pmid(k) in ids, f"{k}: second question on a review that is not an item"

    items, evidence = [], {}
    for k in order:
        p = base_pmid(k)
        d, c = drafts[k], cand[p]
        n_inc = c["n_included_studies"]
        assert c["is_update"] in ("yes", "no"), f"{p}: is_update is '{c['is_update']}'; resolve it in candidates.csv first"
        assert c["is_update"] == "no" or d.get("previous_version"), f"{k}: an update needs a previous_version label in the draft"
        prev = previous.get(ids[k])
        same_comparison = bool(prev) and prev["review"]["pmid"] == p and (prev["intervention"], prev["comparator"]) == (d["intervention"], d["comparator"])
        rubric = prev.get("rubric") if same_comparison else None
        if prev and not same_comparison:
            print(f"   {ids[k]} now points to review {p}, {d['intervention']} versus {d['comparator']} "
                  f"(was {prev['review']['pmid']}, {prev['intervention']} versus {prev['comparator']}): its old rubric is dropped")
        items.append({
            "canary": canary, "id": ids[k], "tier": int(c["tier"]), "item_type": d.get("item_type", "standard"),
            "question": d["question"], "population": d["population"], "intervention": d["intervention"],
            "comparator": d["comparator"], "primary_outcome": d["primary_outcome"],
            "secondary_outcome": d.get("secondary_outcome"), "harm_outcome": d.get("harm_outcome"), "specialty": d["specialty"],
            "review": {"pmid": p, "doi": c["doi"], "first_published": c["first_published"], "search_date": c["search_date"],
                       "is_update": c["is_update"], "n_included_studies": int(n_inc) if n_inc else None,
                       **({"previous_version": d["previous_version"]} if d.get("previous_version") else {})},
            "review_cited_pmids": [x for x in c["review_cited_pmids"].split(";") if x],
            "cleanroom": ids[k] in cleanroom_ids,
            "over_refusal_control": ids[k] in control_ids,
            "reference": d["reference"],
            "contamination_label": "post-cutoff-all" if c["tier"] == "1" else "post-cutoff-openai-google",
            "rubric_version": "draft-0",
            **({"rubric": rubric} if rubric else {}),
            **({"notes": d["notes"]} if d.get("notes") else {}),
        })
        evidence[ids[k]] = {"pmid": p, "draft_key": k,
                            "anchors": {name: {"anchor": a, "sentence": find_sentence(abstracts.get(p, ""), a)}
                                        for name, a in d["anchors"].items()}}

    items_path.write_text(json.dumps(items, indent=1, ensure_ascii=False) + "\n")
    (DATA / "raw" / "item_evidence.json").write_text(json.dumps(evidence, indent=1, ensure_ascii=False) + "\n")

    # screening decisions for every candidate row
    second = {}  # review PMID -> ids of its second questions
    for k in order:
        if "#" in k:
            second.setdefault(base_pmid(k), []).append(ids[k])
    for r in rows:
        p = r["pmid"]
        if p in drafts:
            d = drafts[p]
            r["include"], r["exclude_reason"], r["specialty"] = "yes", "", d["specialty"]
            r["notes"] = f"priority {d['priority']}" + (f"; item {ids[p]}" if p in ids else "; draft not selected") + \
                (f"; second question {', '.join(second[p])}" if p in second else "")
        elif p in excl:
            r["include"], r["exclude_reason"], r["notes"] = "no", excl[p][0], excl[p][1]
        elif r["is_protocol"] == "True":
            r["include"], r["exclude_reason"], r["notes"] = "no", "protocol", ""
        elif r["review_type_hint"] != "intervention":
            r["include"], r["exclude_reason"], r["notes"] = "no", r["review_type_hint"], ""
        elif r["same_search_as_previous"] == "True":
            r["include"], r["exclude_reason"], r["notes"] = "no", "reissue", "same search date as the previous version"
        else:
            raise SystemExit(f"no screening decision for {p}")
    with (DATA / "candidates.csv").open("w", newline="") as f:
        f.write(first_line)
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    inc = sum(r["include"] == "yes" for r in rows)
    with_rubric = sum(1 for it in items if it.get("rubric"))
    print(f"items.json: {len(items)} items ({', '.join(f'{b} {a} to {z}' for b, (a, z) in ranges.items())}; rubric carried over for {with_rubric}; "
          f"{sum(len(v) for v in second.values())} second questions on {len(second)} reviews) | "
          f"candidates: {inc} included, {len(rows) - inc} excluded, {len(rows)} total")


if __name__ == "__main__":
    main()
