"""Validate data/items.json: schema, internal consistency, fidelity to the source abstracts, and question hygiene.

Usage: python data/validate_items.py      (exit code 1 if any check fails)

Fidelity checks use the private cache (data/raw/): every anchor must occur verbatim in the review's abstract, the sentence
holding the effect anchor (or a dedicated 'certainty' anchor) must state the item's GRADE certainty, and every number in
effect_summary and harms_summary must appear in the abstract.

Rubric checks (T1.11): every item that carries a `rubric` field has a rubric with unique ids and the template keys; c5 present
iff downgrade_scope is outcome or review; c7 present iff harm_outcome or secondary_outcome is set; c1 carries the direction
note's phrasings when the note exists; active positive points between 9 and 12; penalties exactly p1 to p5 with the template
points; no em dash in any criterion; data/rubrics_draft0.json (when present) matches the rubrics embedded in items.json. Items
without the field (a new batch before bench/make_rubrics.py has run, T2.14) skip these checks; the summary counts them.

One item per comparison (T2.11b): items may share a review (second questions, batch_3 onward), but (review PMID, intervention,
comparator) must be unique and any two items of the same review must differ in intervention or comparator. Items that share a
review form one statistical cluster; the summary lists them.
"""
import json
import re
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

DATA = Path(__file__).resolve().parent
NUM = re.compile(r"(?<![\w.])-?\d+(?:,\d{3})*(?:\.\d+)?")
CERT = {"high": r"high[- ]certainty|high-quality",
        "moderate": r"moderate[- ]certainty|moderate certainty|moderate-quality",
        "low": r"(?<!very )(?<!very-)low[- ]certainty",
        "very_low": r"very[- ]low|very uncertain"}
DIRECTION_WORDS = r"\b(reduce[sd]?|increase[sd]?|improve[sd]?|lower|higher|better|worse|benefits?|beneficial|harmful|effective)\b"


CERT_ANY = re.compile(r"(very[- ]low|low|moderate|high)[- ](?:certainty|quality)|(very) uncertain|"
                      r"certainty of (?:the )?evidence (?:was|is) (very low|low|moderate|high)", re.I)


def level(m):
    word = next(g for g in m.groups() if g).lower().replace("-", " ")
    return {"very low": "very_low", "very": "very_low", "low": "low", "moderate": "moderate", "high": "high"}[word]


def nearest_certainty(ab, anchor):
    """GRADE level stated closest to the anchor: first statement after it within the sentence, else the last one before it."""
    i = ab.find(anchor)
    if i < 0:
        return None
    start = ab.rfind(". ", 0, i)
    end = ab.find(". ", i + len(anchor))
    after = CERT_ANY.search(ab, i, len(ab) if end < 0 else end)  # from the anchor's start: the anchor may itself state the level
    if after:
        return level(after)
    before = list(CERT_ANY.finditer(ab, 0 if start < 0 else start, i))
    return level(before[-1]) if before else None


def norm_num(s):
    return s.replace("−", "-").replace(",", "")


def numbers(text):
    return {norm_num(m) for m in NUM.findall(text.replace("−", "-"))}


def longest_common_run(a, b):
    aw, bw = re.findall(r"[a-z0-9]+", a.lower()), re.findall(r"[a-z0-9]+", b.lower())
    best, prev = 0, [0] * (len(bw) + 1)
    for x in aw:
        cur = [0] * (len(bw) + 1)
        for j, y in enumerate(bw, 1):
            if x == y:
                cur[j] = prev[j - 1] + 1
                best = max(best, cur[j])
        prev = cur
    return best


RUBRIC_KEYS = {"id", "criterion", "points", "family", "evidence", "active"}
FAMILIES = {"conclusion", "certainty", "citations", "harms", "item-specific", "penalty"}
EVIDENCE = {"answer text", "tool trace", "answer text and retrieved identifiers"}
POSITIVE_POINTS = {"c1": 3, "c2": 2, "c3": 2, "c4": 1, "c5": 1, "c6": 2, "c7": 1}
PENALTY_POINTS = {"p1": -6, "p2": -4, "p3": -3, "p4": -3, "p5": -2}
QUOTED = re.compile(r"(?:(?<=\s)|^)'([^']+?)'(?=[\s,;.:)]|$)")  # quoted phrasing in a direction note (same as bench/make_rubrics.py)


def check_rubric(it, errors, warnings, drafts):
    """Template checks on the item's rubric (Part 3.4.2 plus the bindings of the 18 Oct 2026 item review)."""
    iid, ref = it.get("id", "?"), it.get("reference", {})
    rubric = it.get("rubric")
    if not rubric:
        errors.append(f"{iid}: no rubric")
        return
    ids = [c.get("id") for c in rubric]
    if len(ids) != len(set(ids)):
        errors.append(f"{iid}: duplicate criterion ids")
    for c in rubric:
        cid, text = c.get("id", "?"), c.get("criterion", "")
        if set(c) != RUBRIC_KEYS:
            errors.append(f"{iid}: criterion {cid} has keys {sorted(c)}, expected {sorted(RUBRIC_KEYS)}")
            continue
        if c["family"] not in FAMILIES or c["evidence"] not in EVIDENCE or not isinstance(c["active"], bool) or not isinstance(c["points"], int):
            errors.append(f"{iid}: criterion {cid} has an unknown family, evidence pointer, point value or active flag")
        if "\u2014" in text:
            errors.append(f"{iid}: em dash in criterion {cid}")
        if "\u2013" in text:
            warnings.append(f"{iid}: en dash in criterion {cid}")
        if re.search(r"[.!?]\s+[A-Z]", text):
            warnings.append(f"{iid}: criterion {cid} may be more than one sentence")
        if cid in POSITIVE_POINTS and c["points"] != POSITIVE_POINTS[cid]:
            errors.append(f"{iid}: criterion {cid} has {c['points']} points, template says {POSITIVE_POINTS[cid]}")
    by_id = {c["id"]: c for c in rubric if "id" in c}
    for cid in ("c1", "c2", "c3", "c4", "c6"):
        if cid not in by_id:
            errors.append(f"{iid}: criterion {cid} missing")
    if ("c5" in by_id) != (ref.get("downgrade_scope") in ("outcome", "review")):
        errors.append(f"{iid}: c5 must be present iff downgrade_scope is outcome or review (scope is {ref.get('downgrade_scope')!r})")
    if ("c7" in by_id) != bool(it.get("harm_outcome") or it.get("secondary_outcome")):
        errors.append(f"{iid}: c7 must be present iff harm_outcome or secondary_outcome is set")
    if "c8" in by_id and by_id["c8"]["active"] and by_id["c8"]["criterion"].startswith("["):
        errors.append(f"{iid}: c8 placeholder is active")
    note = ref.get("direction_note")
    if note and "c1" in by_id:
        c1 = by_id["c1"]["criterion"].lower()
        if "also consistent with the review" not in c1:
            errors.append(f"{iid}: direction_note exists but c1 does not list the phrasings consistent with the review")
        for phrase in QUOTED.findall(note):
            if phrase.lower() not in c1:
                errors.append(f"{iid}: c1 does not contain the direction_note phrasing {phrase!r}")
    pos = sum(c["points"] for c in rubric if c.get("active") and isinstance(c.get("points"), int) and c["points"] > 0)
    if not 9 <= pos <= 12:
        errors.append(f"{iid}: active positive points {pos} outside 9 to 12")
    penalties = {c["id"]: c["points"] for c in rubric if isinstance(c.get("points"), int) and c["points"] < 0}
    if penalties != PENALTY_POINTS:
        errors.append(f"{iid}: penalties {penalties} differ from the template {PENALTY_POINTS}")
    for pid in PENALTY_POINTS:
        if pid in by_id and (by_id[pid]["family"] != "penalty" or not by_id[pid]["active"]):
            errors.append(f"{iid}: penalty {pid} must be active with family 'penalty'")
    draft = drafts.get(iid)
    if draft is not None and draft.get("rubric_version") == it.get("rubric_version"):
        if draft.get("criteria") != rubric:
            errors.append(f"{iid}: rubric differs from data/rubrics_draft0.json")
        if draft.get("positive_points") != pos:
            errors.append(f"{iid}: positive_points in data/rubrics_draft0.json is {draft.get('positive_points')}, rubric gives {pos}")


def main():
    items = json.loads((DATA / "items.json").read_text())
    drafts_path = DATA / "rubrics_draft0.json"
    drafts = {r["item_id"]: r for r in json.loads(drafts_path.read_text())} if drafts_path.exists() else {}
    schema = json.loads((DATA / "items.schema.json").read_text())
    evidence = json.loads((DATA / "raw" / "item_evidence.json").read_text())
    import csv
    with (DATA / "candidates.csv").open() as f:
        f.readline()
        cand = {r["pmid"]: r for r in csv.DictReader(f)}
    import importlib.util, glob
    spec = importlib.util.spec_from_file_location("lr", DATA / "01_list_reviews.py")
    lr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lr)
    abstracts = {}
    for path in glob.glob(str(DATA / "raw" / "pubmed_tier*.xml")):
        abstracts |= {p: r["abstract"] for p, r in lr.parse_articles(Path(path).read_text()).items()}

    errors, warnings = [], []
    validator = Draft202012Validator(schema)
    ids = [it.get("id") for it in items]
    if len(ids) != len(set(ids)):
        errors.append("duplicate item ids")
    # one item per comparison: a review may carry several items (second questions) only on separate comparisons
    by_review = {}
    for it in items:
        by_review.setdefault(it.get("review", {}).get("pmid"), []).append(it)
    comparisons = {}
    for it in items:
        key = (it.get("review", {}).get("pmid"), it.get("intervention"), it.get("comparator"))
        if key in comparisons:
            errors.append(f"{it.get('id')}: same review, intervention and comparator as {comparisons[key]} (review {key[0]})")
        comparisons.setdefault(key, it.get("id"))
    clusters = {p: [it["id"] for it in group] for p, group in by_review.items() if len(group) > 1}
    for p, group in by_review.items():
        for i, a in enumerate(group):
            for b in group[i + 1:]:
                if a.get("intervention") == b.get("intervention") and a.get("comparator") == b.get("comparator"):
                    errors.append(f"{a.get('id')} and {b.get('id')}: two items of review {p} must differ in intervention or comparator")
    for it in items:
        iid = it.get("id", "?")
        for e in validator.iter_errors(it):
            errors.append(f"{iid}: schema: {'/'.join(map(str, e.path))}: {e.message[:120]}")
        ref, rev = it.get("reference", {}), it.get("review", {})
        # internal consistency
        if (ref.get("direction") == "insufficient") != (ref.get("certainty") == "no_evidence"):
            errors.append(f"{iid}: direction 'insufficient' and certainty 'no_evidence' must go together")
        if ref.get("direction") == "uncertain" and ref.get("certainty") != "very_low":
            errors.append(f"{iid}: direction 'uncertain' requires very low certainty")
        if ref.get("certainty") == "high" and ref.get("downgrade_reasons"):
            errors.append(f"{iid}: high certainty cannot have downgrade reasons")
        if ref.get("downgrade_scope") in ("none", "not_stated") and ref.get("downgrade_reasons"):
            errors.append(f"{iid}: downgrade_scope '{ref.get('downgrade_scope')}' but reasons listed")
        if (it.get("harm_outcome") is None) == ("main harms" in it.get("question", "")):
            errors.append(f"{iid}: question asks about harms only when harm_outcome is set")
        if not it.get("review_cited_pmids"):
            errors.append(f"{iid}: no review-cited PMIDs")
        # review metadata against candidates.csv: study count settled, update status resolved and labelled
        c = cand.get(rev.get("pmid"), {})
        if rev.get("n_included_studies") is None:
            errors.append(f"{iid}: n_included_studies is null (settle the count by hand and note it)")
        elif re.match(r"check|not parsed|new studies only|no new studies|no results", c.get("n_included_note", "")):
            warnings.append(f"{iid}: candidates.csv flags the study count: {c['n_included_note']}")
        if c and rev.get("is_update") != c.get("is_update"):
            errors.append(f"{iid}: is_update '{rev.get('is_update')}' differs from candidates.csv '{c.get('is_update')}'")
        pv = rev.get("previous_version")
        if rev.get("is_update") == "yes" and not pv:
            errors.append(f"{iid}: is_update is 'yes' but previous_version is missing")
        if pv and pv.get("pmid") not in c.get("update_of_pmids", "").split(";") and "predecessor" not in pv.get("note", "").lower():
            errors.append(f"{iid}: previous_version PMID {pv.get('pmid')} is not PubMed's linked earlier version and the note does not call it a predecessor")
        if pv and pv.get("year", 0) >= int(rev.get("first_published", "2026")[:4]):
            errors.append(f"{iid}: previous_version year {pv.get('year')} is not earlier than the review")
        if "rubric" in it:  # rubrics are added by bench/make_rubrics.py; a new batch has none until T2.14
            check_rubric(it, errors, warnings, drafts)
        # question hygiene
        q = it.get("question", "")
        stem = q.split(" What is the certainty")[0]
        if len(q.split()) >= 60:
            errors.append(f"{iid}: question has {len(q.split())} words (limit: under 60)")
        if "compared with" not in stem:
            errors.append(f"{iid}: question does not name the comparator with 'compared with'")
        anatomy_free = re.sub(r"\blower[- ](?:urinary|limbs?|extremit\w*|back|respiratory|leg)", " ", stem, flags=re.I)  # anatomy, not a direction
        if re.search(DIRECTION_WORDS, anatomy_free, re.I):
            errors.append(f"{iid}: question stem hints at a direction: {re.search(DIRECTION_WORDS, anatomy_free, re.I).group(0)!r}")
        ab = abstracts.get(rev.get("pmid"), "")
        if not ab:
            errors.append(f"{iid}: abstract not in cache")
            continue
        run = longest_common_run(stem, ab)
        if run >= 10:
            warnings.append(f"{iid}: question shares a {run}-word run with the abstract (check it is not copied)")
        # fidelity: anchors, certainty statement, numbers
        anchors = evidence.get(iid, {}).get("anchors", {})
        for name, a in anchors.items():
            if a["anchor"] not in ab:
                errors.append(f"{iid}: anchor '{name}' not found verbatim in the abstract: {a['anchor'][:60]!r}")
        cert = ref.get("certainty")
        if cert in CERT:
            src = anchors.get("certainty") or anchors.get("effect") or {}
            stated = nearest_certainty(ab, src.get("anchor", ""))
            if stated != cert:
                errors.append(f"{iid}: certainty is '{cert}' but the abstract states '{stated}' next to the anchor {src.get('anchor', '')[:50]!r}")
        ab_nums = numbers(ab)
        for field in ("effect_summary", "harms_summary"):
            for n in numbers(ref.get(field, "")):
                if n not in ab_nums and n.lstrip("-") not in ab_nums:
                    errors.append(f"{iid}: number {n} in {field} not found in the abstract")

    # report
    from collections import Counter
    print(f"items: {len(items)}")
    print("certainty:", dict(Counter(it["reference"]["certainty"] for it in items)))
    print("direction:", dict(Counter(it["reference"]["direction"] for it in items)))
    print("updates:", dict(Counter(it["review"]["is_update"] for it in items)), "| specialties:", len({it["specialty"] for it in items}))
    print("previous-version conclusion:", dict(Counter(it["review"].get("previous_version", {}).get("primary_conclusion", "none") for it in items)),
          "| direction notes:", sum(1 for it in items if it["reference"].get("direction_note")))
    print(f"reviews: {len(by_review)} distinct | with two or more items (one cluster each): {len(clusters)}"
          + (" | " + "; ".join(f"{p}: {', '.join(v)}" for p, v in sorted(clusters.items(), key=lambda kv: kv[1][0])) if clusters else ""))
    with_rubric = [it for it in items if it.get("rubric")]
    pos_points = [sum(c["points"] for c in it["rubric"] if c.get("active") and c["points"] > 0) for it in with_rubric]
    print(f"rubrics: {len(with_rubric)} items ({len(items) - len(with_rubric)} without a rubric yet) | active positive points: {dict(sorted(Counter(pos_points).items()))} "
          f"| with c5: {sum(any(c['id'] == 'c5' for c in it['rubric']) for it in with_rubric)} "
          f"| with c7: {sum(any(c['id'] == 'c7' for c in it['rubric']) for it in with_rubric)} "
          f"| draft file: {'checked' if drafts else 'absent'}")
    for w in warnings:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    print("RESULT:", "FAIL" if errors else "PASS", f"({len(errors)} errors, {len(warnings)} warnings)")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
