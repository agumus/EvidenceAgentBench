"""T1.4: list candidate Cochrane reviews with their metadata and review-cited PMIDs.

Tier 1 (post-cutoff for the whole panel): "Cochrane Database Syst Rev"[ta] AND Review[pt] AND 2026/07/01:<end>[dp]
Tier 2 (reserve):                         same query with 2026/05/01:2026/06/30

Writes
  data/candidates.csv          one row per review: metadata and screening flags only (no abstract text)
  data/candidates_meta.json    queries, run date, counts
  data/raw/                    cached PubMed XML and Europe PMC JSON (git-ignored; contains abstracts)

Usage: python data/01_list_reviews.py [--end 2026/10/21] [--tier2] [--refresh]
Reads NCBI_API_KEY and NCBI_EMAIL from .env (10 requests/s with a key).
"""
import argparse
import csv
import datetime as dt
import difflib
import json
import os
import re
import time
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
DATA, RAW = ROOT / "data", ROOT / "data" / "raw"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"
load_dotenv(ROOT / ".env")
NCBI = {"api_key": os.getenv("NCBI_API_KEY", ""), "email": os.getenv("NCBI_EMAIL", ""), "tool": "evidence-agent-bench"}
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
WORDNUM = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
                                         "sixteen seventeen eighteen nineteen twenty".split())} | {"no": 0}
CLIENT = httpx.Client(timeout=60, headers={"User-Agent": "evidence-agent-bench/0.1 (research; contact via NCBI_EMAIL)"})


# ---------------------------------------------------------------- HTTP with cache, politeness and retries
def get(url, params=None, cache=None, refresh=False, pause=0.12, as_json=False):
    if cache and cache.exists() and not refresh:
        text = cache.read_text()
        return json.loads(text) if as_json else text
    for attempt in range(6):
        try:
            r = CLIENT.get(url, params=params)
            if r.status_code in (429, 500, 502, 503, 504):
                raise httpx.HTTPStatusError(f"HTTP {r.status_code}", request=r.request, response=r)
            r.raise_for_status()
            time.sleep(pause)
            if cache:
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_text(r.text)
            return r.json() if as_json else r.text
        except (httpx.HTTPError, json.JSONDecodeError) as e:
            wait = 2 ** attempt
            print(f"   retry {attempt + 1} in {wait}s after {type(e).__name__}: {str(e)[:80]}")
            time.sleep(wait)
    raise RuntimeError(f"giving up on {url}")


# ---------------------------------------------------------------- PubMed
def esearch(term, cache, refresh):
    d = get(f"{EUTILS}/esearch.fcgi", {"db": "pubmed", "term": term, "retmode": "json", "retmax": 1000, **NCBI},
            cache=cache, refresh=refresh, as_json=True)
    return d["esearchresult"]["idlist"], int(d["esearchresult"]["count"])


def efetch_xml(pmids, cache, refresh):
    return get(f"{EUTILS}/efetch.fcgi", {"db": "pubmed", "id": ",".join(pmids), "retmode": "xml", **NCBI},
               cache=cache, refresh=refresh)


def text_of(el):
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip() if el is not None else ""


def iso_date(el):
    if el is None:
        return ""
    y, m, d = el.findtext("Year"), el.findtext("Month") or "", el.findtext("Day") or ""
    if not y:
        return ""
    m = MONTHS.get(m[:3].lower(), int(m) if m.isdigit() else 0)
    return f"{y}-{m:02d}-{int(d):02d}" if m and d else (f"{y}-{m:02d}" if m else y)


def parse_articles(xml_text):
    out = {}
    for art in ET.fromstring(xml_text).findall(".//PubmedArticle"):
        mc = art.find("MedlineCitation")
        pmid = mc.findtext("PMID")
        a = mc.find("Article")
        sections = [(t.get("Label") or "", text_of(t)) for t in a.findall("Abstract/AbstractText")]
        doi = next((text_of(e) for e in art.findall(".//ArticleIdList/ArticleId") if e.get("IdType") == "doi"), "") or \
            next((text_of(e) for e in a.findall("ELocationID") if e.get("EIdType") == "doi"), "")
        refs, included = reference_pmids(art)
        out[pmid] = {
            "pmid": pmid,
            "title": text_of(a.find("ArticleTitle")),
            "doi": doi,
            "article_date": iso_date(a.find("ArticleDate")),
            "journal_date": iso_date(a.find("Journal/JournalIssue/PubDate")),
            "pub_types": [text_of(p) for p in a.findall("PublicationTypeList/PublicationType")],
            "update_of": [c.findtext("PMID") for c in mc.findall("CommentsCorrectionsList/CommentsCorrections")
                          if c.get("RefType") == "UpdateOf" and c.findtext("PMID")],
            "abstract_labels": [lab for lab, _ in sections],
            "sections": sections,
            "abstract": " ".join(f"{lab}: {txt}" if lab else txt for lab, txt in sections),
            "pubmed_ref_pmids": refs[0], "n_pubmed_refs": refs[1], "included_study_pmids": included,
        }
    return out


def reference_pmids(art):
    """All PMIDs in PubMed's ReferenceList(s); plus the 'studies included in this review' block when PubMed sections it."""
    def collect(el):
        return [a.text.strip() for r in el.iter("Reference") for a in r.iter("ArticleId")
                if a.get("IdType") == "pubmed" and a.text and a.text.strip().isdigit()]
    top = art.findall("PubmedData/ReferenceList")
    all_pmids = [p for rl in top for p in collect(rl)]
    n_refs = sum(1 for rl in top for _ in rl.iter("Reference"))
    included = [p for rl in art.iter("ReferenceList")
                if (rl.findtext("Title") or "").strip().lower().startswith("references to studies included") for p in collect(rl)]
    return (sorted(set(all_pmids), key=int), n_refs), sorted(set(included), key=int)


def section(rec, *names):
    for lab, txt in rec["sections"]:
        if lab.upper() in names:
            return txt
    return ""


# ---------------------------------------------------------------- flags derived from the abstract (stored as flags only)
def is_protocol(rec):
    ab = rec["abstract"].lower()
    labels = {lab.upper() for lab in rec["abstract_labels"] if lab}
    return "this is a protocol" in ab or (bool(labels) and labels <= {"OBJECTIVES", "BACKGROUND", "RATIONALE"})


def review_type_hint(rec):
    s = (rec["title"] + " " + rec["abstract"]).lower()
    for key, pats in [("diagnostic", ["diagnostic test accuracy", "diagnostic accuracy"]),
                      ("overview", ["overview of cochrane reviews", "overview of systematic reviews", "an overview of reviews"]),
                      ("prognosis", ["prognostic", "prognosis review"]),
                      ("qualitative", ["qualitative evidence synthesis"]),
                      ("methodology", ["methodology review"]),
                      ("scoping", ["scoping review", "evidence map", "mapping review"])]:
        if any(p in s for p in pats):
            return key
    return "intervention"


def certainty_levels(ab):
    found = re.findall(r"\b(very low|low|moderate|high)[- ]certainty", ab.lower())
    return ";".join(sorted(set(found), key=["high", "moderate", "low", "very low"].index))


NUM = r"(\d+|" + "|".join(sorted(WORDNUM, key=len, reverse=True)) + r")"
UNIT = r"(?:stud(?:y|ies)|trials?|rcts?|reviews)\b"


def n_included(rec):
    """(number of included studies, note), read only from the first two sentences of INCLUDED STUDIES / MAIN RESULTS.

    Explicit totals win; counts of new, ongoing, awaiting or excluded studies are never taken as the total.
    Anything uncertain is left blank with a note for manual screening (T1.8)."""
    txt = section(rec, "INCLUDED STUDIES", "MAIN RESULTS", "RESULTS")
    if not txt:
        return "", "no results section"
    val = lambda m: int(m.group(1)) if m.group(1).isdigit() else WORDNUM[m.group(1)]
    sents = re.split(r"(?<=[.;])\s+", txt.replace(",", "").lower())[:3]
    span = rf"\s+{NUM}\s+(?:[\w()-]+\s+){{0,5}}?{UNIT}"
    for sent in sents:  # explicit totals of the whole review win ("In total, N studies compared X" is a subset and does not count)
        m = re.search(rf"\b(?:includ(?:es|ed|e)|identified|contains?)\s+a total of{span}", sent) \
            or re.search(rf"\bmaking a total of{span}", sent) \
            or re.search(rf"^a total of{span}.*?(?:met|were included|included)", sent)
        if m:
            return val(m), ""
    for sent in sents[:2]:
        if re.search(r"awaiting|ongoing|excluded", sent):
            continue
        if re.search(r"\bno new (?:\w+ )?(?:studies|trials|rcts)\b", sent):
            return "", "no new studies in this update; total not stated in the first sentences"
        if re.search(r"\b(?:no|did not (?:identify|find) any|zero) (?:\w+ ){0,3}?(?:eligible |relevant )?(?:studies|trials|rcts)\b", sent) \
                and not re.search(rf"\b(?:\d+|{'|'.join(w for w in WORDNUM if w not in ('no', 'zero'))})\b", sent):
            return 0, "empty review"
        for pat in [rf"\b(?:includ(?:ed|es|e)|identified|found|analysed|analyzed)\s+{NUM}\s+(?:[\w()-]+\s+){{0,5}}?{UNIT}",
                    rf"\b{NUM}\s+(?:[\w()-]+\s+){{0,5}}?{UNIT}"]:
            m = re.search(pat, sent)
            if m:
                if re.search(r"\bnew\b", m.group(0)):
                    return "", f"new studies only: {val(m)}; total not stated in the first sentences"
                extra = re.search(rf"{re.escape(m.group(0))}\s+and\s+{NUM}\s+(?:quasi|cluster|non-?randomi[sz]ed|controlled)", sent)
                if extra:  # "three RCTs and one quasi-RCT": the review's total is the sum
                    return val(m) + val(extra), f"{val(m)} randomised plus {val(extra)} other-design studies"
                return val(m), ""
    return "", "not parsed"


def search_date(rec):
    sents = re.split(r"(?<=[.;])\s+", section(rec, "SEARCH METHODS", "SEARCH STRATEGY") or rec["abstract"])
    month = r"(January|February|March|April|May|June|July|August|September|October|November|December)"
    for s in sents:
        if re.search(r"search", s, re.I) and re.search(r"20\d\d", s):
            m = re.search(rf"(\d{{1,2}})\s+{month}\s+(20\d\d)", s) or re.search(rf"{month}\s+(\d{{1,2}}),\s+(20\d\d)", s)
            if m:
                g = m.groups()
                day, mon, yr = (g[0], g[1], g[2]) if g[0].isdigit() else (g[1], g[0], g[2])
                return f"{yr}-{MONTHS[mon[:3].lower()]:02d}-{int(day):02d}"
            m = re.search(rf"{month}\s+(20\d\d)", s)
            if m:
                return f"{m.group(2)}-{MONTHS[m.group(1)[:3].lower()]:02d}"
    return ""


def update_of_kind(rec, prev):
    """What PubMed's UpdateOf link points to: 'review' (an earlier version), 'protocol' (so this is a first version),
    '' (no link) or 'unknown' (linked record not fetched)."""
    kinds = {("unknown" if u not in prev else "protocol" if is_protocol(prev[u]) else "review") for u in rec["update_of"]}
    return next((k for k in ("review", "protocol", "unknown") if k in kinds), "")


def is_update(rec, prev):
    """'yes' if the text says so or PubMed links an earlier review version; 'no' if the only linked record is the protocol
    and the DOI is .pub2 or lower; 'check' only when the DOI suggests a later version that PubMed does not link."""
    s = (rec["title"] + " " + rec["abstract"]).lower()
    kind = update_of_kind(rec, prev)
    if kind == "review" or re.search(r"\bthis (?:is an |is the )?update\b|\bthis updated review\b|\bthis review update\b"
                                     r"|\bupdate of (?:our|the|a) (?:previous|previously|earlier)", s):
        return "yes"
    if kind == "unknown":
        return "check"
    m = re.search(r"\.pub(\d+)$", rec["doi"])
    return "check" if m and int(m.group(1)) >= 3 else "no"


def similarity(a, b):
    norm = lambda x: re.sub(r"\W+", " ", x.lower()).strip()
    return round(difflib.SequenceMatcher(None, norm(a), norm(b)).ratio(), 3) if a and b else ""


# ---------------------------------------------------------------- Europe PMC
def epmc_core(pmids, refresh):
    out = {}
    for i in range(0, len(pmids), 40):
        chunk = pmids[i:i + 40]
        q = "(" + " OR ".join(f"EXT_ID:{p}" for p in chunk) + ") AND SRC:MED"
        d = get(f"{EPMC}/search", {"query": q, "format": "json", "resultType": "core", "pageSize": 100},
                cache=RAW / "epmc" / f"core_{chunk[0]}_{len(chunk)}.json", refresh=refresh, pause=0.25, as_json=True)
        for r in d.get("resultList", {}).get("result", []):
            out[r.get("pmid")] = {"epmc_doi": r.get("doi", ""), "first_pdate": r.get("firstPublicationDate", ""),
                                  "is_open_access": r.get("isOpenAccess", ""), "license": r.get("license", "")}
    return out


def epmc_references(pmid, refresh):
    pmids, total, page = [], None, 1
    while True:
        d = get(f"{EPMC}/MED/{pmid}/references", {"format": "json", "pageSize": 1000, "page": page},
                cache=RAW / "epmc" / "refs" / f"{pmid}_p{page}.json", refresh=refresh, pause=0.25, as_json=True)
        total = int(d.get("hitCount", 0))
        refs = (d.get("referenceList") or {}).get("reference", []) or []
        pmids += [r["id"] for r in refs if r.get("source") == "MED" and r.get("id")]
        if not refs or page * 1000 >= total:
            break
        page += 1
    return sorted(set(pmids), key=int), total


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", default="2026/10/21")
    ap.add_argument("--tier2", action="store_true")
    ap.add_argument("--refresh", action="store_true", help="ignore the cache and re-download")
    args = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    canary_file = DATA / "CANARY.txt"
    if not canary_file.exists():
        canary_file.write_text(f"EVIDENCEAGENTBENCH-CANARY-{uuid.uuid4()}\n")
    canary = canary_file.read_text().strip()

    base = '"Cochrane Database Syst Rev"[ta] AND Review[pt] AND '
    tiers = {1: base + f"2026/07/01:{args.end}[dp]"}
    if args.tier2:
        tiers[2] = base + "2026/05/01:2026/06/30[dp]"
    tag = dt.date.today().isoformat()

    records, counts = {}, {}
    for tier, term in tiers.items():
        ids, count = esearch(term, RAW / f"esearch_tier{tier}_{tag}.json", args.refresh)
        counts[tier] = count
        print(f"tier {tier}: {count} records for {term}")
        for i in range(0, len(ids), 50):
            chunk = ids[i:i + 50]
            recs = parse_articles(efetch_xml(chunk, RAW / f"pubmed_tier{tier}_{tag}_{i:03d}.xml", args.refresh))
            for p, r in recs.items():
                r["tier"] = tier
                records.setdefault(p, r)

    # previous versions, to catch "updates" whose text is unchanged
    prev_ids = sorted({u for r in records.values() for u in r["update_of"]} - set(records))
    prev = {}
    for i in range(0, len(prev_ids), 50):
        prev |= parse_articles(efetch_xml(prev_ids[i:i + 50], RAW / f"pubmed_previous_{tag}_{i:03d}.xml", args.refresh))
    print(f"previous versions fetched: {len(prev)}")

    core = epmc_core(sorted(records), args.refresh)
    rows = []
    for n, (p, r) in enumerate(sorted(records.items(), key=lambda kv: (kv[1]["tier"], kv[1]["journal_date"], kv[0])), 1):
        epmc_cited, n_epmc_refs = epmc_references(p, args.refresh)
        own = {p, *r["update_of"]}  # the review itself and its earlier versions are not "cited evidence"
        cited = sorted((set(r["pubmed_ref_pmids"]) | set(epmc_cited)) - own, key=int)
        sims = [similarity(r["abstract"], prev[u]["abstract"]) for u in r["update_of"] if u in prev]
        prev_dates = sorted({search_date(prev[u]) for u in r["update_of"] if u in prev} - {""})
        sd = search_date(r)
        n_inc, n_note = n_included(r)
        c = core.get(p, {})
        rows.append({
            "pmid": p, "doi": r["doi"] or c.get("epmc_doi", ""), "title": r["title"], "tier": r["tier"],
            "first_published": r["article_date"] or c.get("first_pdate", "") or r["journal_date"],
            "journal_date": r["journal_date"], "epmc_first_pdate": c.get("first_pdate", ""),
            "is_protocol": is_protocol(r), "review_type_hint": review_type_hint(r), "is_update": is_update(r, prev),
            "update_of_pmids": ";".join(r["update_of"]), "update_of_kind": update_of_kind(r, prev),
            "max_similarity_to_previous": max([s for s in sims if s != ""], default=""),
            "previous_search_dates": ";".join(prev_dates),
            "same_search_as_previous": bool(sd and sd in prev_dates),
            "has_grade_wording": "certainty" in r["abstract"].lower(), "certainty_levels": certainty_levels(r["abstract"]),
            "n_included_studies": n_inc, "n_included_note": n_note, "search_date": sd,
            "review_cited_pmids": ";".join(cited), "n_review_cited_pmids": len(cited),
            "included_study_pmids": ";".join(x for x in r["included_study_pmids"] if x not in own),
            "n_references_pubmed": r["n_pubmed_refs"], "n_references_epmc": n_epmc_refs,
            "is_open_access": c.get("is_open_access", ""), "license": c.get("license", ""),
            "specialty": "", "include": "", "exclude_reason": "", "notes": "",
        })
        if n % 10 == 0:
            print(f"   references fetched for {n}/{len(records)}")

    out = DATA / "candidates.csv"
    manual = ("specialty", "include", "exclude_reason", "notes")
    if out.exists():  # keep hand-entered screening decisions when the list is regenerated
        with out.open() as f:
            f.readline()
            kept = {r["pmid"]: r for r in csv.DictReader(f)}
        for row in rows:
            for k in manual:
                if kept.get(row["pmid"], {}).get(k):
                    row[k] = kept[row["pmid"]][k]
    with out.open("w", newline="") as f:
        f.write(f"# {canary} | generated {dt.datetime.now().isoformat(timespec='seconds')} by data/01_list_reviews.py; "
                f"read with pandas.read_csv(path, skiprows=1)\n")
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    meta = {"canary": canary, "run_at": dt.datetime.now().isoformat(timespec="seconds"), "queries": tiers,
            "esearch_counts": counts, "rows": len(rows), "previous_versions_fetched": len(prev)}
    (DATA / "candidates_meta.json").write_text(json.dumps(meta, indent=2) + "\n")

    # ------------------------------------------------------------ done-when check (T1.4) and screening overview
    t1 = [r for r in rows if r["tier"] == 1]
    non_prot = [r for r in t1 if not r["is_protocol"]]
    pct = lambda xs, f: f"{sum(1 for x in xs if f(x))}/{len(xs)}" if xs else "0/0"
    print(f"\nwrote {out} ({len(rows)} rows; tier 1: {len(t1)})")
    print("T1.4 done-when:")
    print(f"  pmid, doi, first_published, tier present (tier 1): {pct(t1, lambda r: all([r['pmid'], r['doi'], r['first_published'], r['tier']]))}")
    print(f"  non-empty review_cited_pmids, all tier-1 rows:    {pct(t1, lambda r: r['n_review_cited_pmids'] > 0)}")
    print(f"  non-empty review_cited_pmids, excl. protocols:     {pct(non_prot, lambda r: r['n_review_cited_pmids'] > 0)}")
    print("Screening overview (tier 1):")
    print(f"  protocols: {sum(r['is_protocol'] for r in t1)} | review types: "
          f"{ {k: sum(1 for r in t1 if r['review_type_hint'] == k) for k in sorted({r['review_type_hint'] for r in t1})} }")
    print(f"  is_update yes/check/no: {[sum(1 for r in t1 if r['is_update'] == k) for k in ('yes', 'check', 'no')]}"
          f" | text >= 0.95 similar to previous version: {[r['pmid'] for r in t1 if r['max_similarity_to_previous'] not in ('',) and r['max_similarity_to_previous'] >= 0.95]}"
          f" | same search date as previous version: {[r['pmid'] for r in t1 if r['same_search_as_previous']]}")
    print(f"  included-study PMIDs available (sectioned reference list): {pct(non_prot, lambda r: bool(r['included_study_pmids']))}")
    print(f"  with GRADE wording: {pct(non_prot, lambda r: r['has_grade_wording'])} non-protocols | "
          f"any moderate/high: {pct(non_prot, lambda r: any(k in r['certainty_levels'] for k in ('moderate', 'high')))}")
    print(f"  n_included parsed: {pct(non_prot, lambda r: r['n_included_studies'] != '')} | search date parsed: {pct(non_prot, lambda r: bool(r['search_date']))}"
          f" | median cited PMIDs (non-protocol): {sorted(r['n_review_cited_pmids'] for r in non_prot)[len(non_prot) // 2] if non_prot else 0}")


if __name__ == "__main__":
    main()
