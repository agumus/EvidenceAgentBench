"""Shared literature tools for EvidenceAgentBench (Part 3.5.2 of the playbook).

Every model gets the same three tools with the same bounds:

  pubmed_search(query, max_results)    E-utilities esearch (relevance order) plus esummary: PMID, date, journal, DOI,
                                       publication types and title; at most 8 records, no abstracts.
  pubmed_fetch(pmids)                  E-utilities efetch: title, journal, date, publication types, DOI and abstract for
                                       at most 3 PMIDs per call.
  europepmc_search(query, page_size)   Europe PMC REST search: identifiers, source, journal, year, title and the start
                                       of the abstract; at most 8 records.

Every result starts with a line "RETRIEVED_IDS: PMID:... DOI:..." that lists the identifiers the result contains. The
harness reads these lines (`retrieved_identifiers`) to build the per-sample list of retrieved identifiers that the judge
sees, so a citation in an answer can always be checked against what the agent actually saw.

Clean-room condition: the tool factories take `maxdate` (the review's search date, YYYY-MM-DD), `blocked` (the review's
PMID and DOI) and `block_cdsr`. Searches are date-limited at the source, blocked identifiers never appear in a result,
pubmed_fetch refuses them, records dated after `maxdate` are dropped, and `block_cdsr` hides the Cochrane Database of
Systematic Reviews (Part 3.2).

Politeness and robustness: NCBI calls go through one lock at 10 requests per second with an API key (3 without), Europe
PMC at 5 per second; HTTP 429 and 5xx responses and network errors are retried with exponential backoff. Responses are
cached in memory and under data/raw/http_cache/ (git-ignored); the cache key and the cached record never contain the
API key or the e-mail. NCBI_API_KEY and NCBI_EMAIL are read from the environment (.env through python-dotenv) and are
never written to a result, an error message or a log.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from datetime import date, datetime
from pathlib import Path

import anyio
import httpx
from dotenv import load_dotenv
from inspect_ai.model import ChatMessage, ChatMessageTool
from inspect_ai.tool import Tool, ToolError, tool

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"
CDSR = "Cochrane Database Syst Rev"
CACHE_DIR = ROOT / "data" / "raw" / "http_cache"

MAX_SEARCH_RESULTS = 8          # records per search call
MAX_FETCH_PMIDS = 3             # records per fetch call
ABSTRACT_CHARS = 7500           # per fetched abstract (Cochrane abstracts run to about 7,100 characters)
FETCH_MAX_OUTPUT = 32_768       # Inspect truncation limit for pubmed_fetch (3 full abstracts fit; default is 16 KB)
EPMC_ABSTRACT_CHARS = 1200      # per Europe PMC hit
HTTP_ATTEMPTS = 4               # 1 try plus 3 retries: 1, 2, 4 s backoff
TOOL_NAMES = ("pubmed_search", "pubmed_fetch", "europepmc_search")
ID_LINE = "RETRIEVED_IDS:"

# A PMID is 7 or 8 digits not starting with 0, not preceded by a letter, digit or dot (so "e2426225" in an article number
# and "NCT01234567" are not PMIDs) and not followed by a digit or a dot.
PMID_RE = re.compile(r"(?<![\w.])[1-9]\d{6,7}(?![\d.])")
# A DOI may contain parentheses (Elsevier: 10.1016/S0140-6736(16)30272-0); trailing punctuation and an unbalanced closing
# parenthesis are stripped afterwards by clean_doi().
DOI_RE = re.compile(r"10\.\d{4,9}/[^\s|,;\"'<>\[\]]+")


def clean_doi(doi: str) -> str:
    """Strip what prose glues to the end of a DOI: punctuation, markdown emphasis and unbalanced closing brackets.

    Seen in the Stage A matrix (25 Oct 2026): "10.1002/14651858.CD010051.pub3**", "10.1038/s41591-024-03132-1).**",
    "10.1002/14651858.CD004152.pub5)**". Balanced parentheses inside Elsevier DOIs stay ("10.1016/S0140-6736(16)30272-0").
    """
    while True:
        new = doi.rstrip(".,;:*_`'\"")
        while new.endswith(")") and new.count(")") > new.count("("):
            new = new[:-1]
        while new.endswith("}") and new.count("}") > new.count("{"):
            new = new[:-1]
        if new == doi:
            return doi
        doi = new
_MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


# ----------------------------------------------------------------------------------------------------------------------
# HTTP layer: rate limit, retries, cache
# ----------------------------------------------------------------------------------------------------------------------
class _RateLimiter:
    """Serialises calls to one host and keeps a minimum interval between them."""

    def __init__(self, min_interval: float) -> None:
        self.min_interval = min_interval
        self._lock = anyio.Lock()
        self._last = 0.0

    async def wait(self) -> None:
        async with self._lock:
            delay = self._last + self.min_interval - time.monotonic()
            if delay > 0:
                await anyio.sleep(delay)
            self._last = time.monotonic()


def _ncbi_params() -> dict[str, str]:
    p = {"tool": "evidence-agent-bench"}
    if email := os.environ.get("NCBI_EMAIL", "").strip():
        p["email"] = email
    if key := os.environ.get("NCBI_API_KEY", "").strip():
        p["api_key"] = key
    return p


_NCBI = _RateLimiter(0.1 if os.environ.get("NCBI_API_KEY", "").strip() else 0.34)
_EPMC = _RateLimiter(0.2)
_MEMORY: dict[str, str] = {}
_SECRET_KEYS = ("api_key", "email", "tool")


def _cache_key(url: str, params: dict) -> str:
    public = {k: v for k, v in params.items() if k not in _SECRET_KEYS}
    return hashlib.sha1(json.dumps([url, public], sort_keys=True).encode()).hexdigest()


def _cache_read(key: str) -> str | None:
    if key in _MEMORY:
        return _MEMORY[key]
    path = CACHE_DIR / f"{key}.json"
    if path.exists():
        text = json.loads(path.read_text(encoding="utf-8"))["text"]
        _MEMORY[key] = text
        return text
    return None


def _cache_write(key: str, url: str, params: dict, text: str) -> None:
    _MEMORY[key] = text
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    record = {"url": url, "params": {k: v for k, v in params.items() if k not in _SECRET_KEYS},
              "fetched_at": datetime.now().isoformat(timespec="seconds"), "text": text}
    (CACHE_DIR / f"{key}.json").write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")


async def _get(label: str, url: str, params: dict, limiter: _RateLimiter) -> str:
    """Cached, rate-limited GET with retries. Error messages name the service and the status only (never the URL)."""
    key = _cache_key(url, params)
    if (cached := _cache_read(key)) is not None:
        return cached
    last = "no response"
    for attempt in range(HTTP_ATTEMPTS):
        if attempt:
            await anyio.sleep(2 ** (attempt - 1))
        await limiter.wait()
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(45.0)) as client:
                r = await client.get(url, params=params)
        except httpx.HTTPError as e:            # str(e) could carry the URL with the key: report the type only
            last = type(e).__name__
            continue
        if r.status_code == 200:
            _cache_write(key, url, params, r.text)
            return r.text
        last = f"HTTP {r.status_code}"
        if r.status_code not in (429, 500, 502, 503, 504):
            break
    raise ToolError(f"{label} request failed ({last}). Try again or rephrase the query.")


# ----------------------------------------------------------------------------------------------------------------------
# Identifiers and dates
# ----------------------------------------------------------------------------------------------------------------------
def _norm_doi(doi: str | None) -> str:
    return (doi or "").strip().lower().removeprefix("https://doi.org/").removeprefix("doi:").strip()


def _block_set(blocked: Iterable[str] | None) -> set[str]:
    out = set()
    for b in blocked or []:
        b = str(b or "").strip()
        if b:
            out.add(_norm_doi(b) if b.lower().startswith("10.") else b)
    return out


def _is_blocked(block: set[str], pmid: str | None, doi: str | None) -> bool:
    return bool(block) and ((pmid or "") in block or (_norm_doi(doi) in block if doi else False))


def _id_line(ids: list[str]) -> str:
    """The identifier header: tokens PMID:<n>, DOI:<doi> or EPMC:<source>:<id>, in order, without duplicates."""
    seen: dict[str, None] = {}
    for i in ids:
        seen.setdefault(i, None)
    return f"{ID_LINE} {' '.join(seen) if seen else 'none'}"


def _parse_maxdate(maxdate: str | None) -> date | None:
    if not maxdate:
        return None
    parts = [int(p) for p in re.findall(r"\d+", maxdate)[:3]]
    while len(parts) < 3:                       # month- or year-precision search dates: use the end of the period
        parts.append(12 if len(parts) == 1 else 28)
    return date(parts[0], parts[1], min(parts[2], 28))


def _after(y: int | None, m: int | None, d: int | None, maxdate: date | None) -> bool:
    """True when a (possibly partial) publication date lies after maxdate. Unknown parts are read leniently."""
    if maxdate is None or y is None:
        return False
    if y != maxdate.year:
        return y > maxdate.year
    if m is None or m != maxdate.month:
        return (m or 0) > maxdate.month
    return (d or 0) > maxdate.day


def _ymd_from_text(text: str) -> tuple[int | None, int | None, int | None]:
    """'2026 Jul 2', '2025-11-28', '2024 Jan-Feb' or '2023' to a (year, month, day) triple."""
    m = re.match(r"\s*(\d{4})(?:[-/ ]+([A-Za-z]{3,}|\d{1,2}))?(?:[-/ ]+(\d{1,2}))?", text or "")
    if not m:
        return None, None, None
    y = int(m.group(1))
    mo = m.group(2)
    month = (_MONTHS.get(mo[:3].lower()) if mo and mo[:1].isalpha() else int(mo)) if mo else None
    day = int(m.group(3)) if m.group(3) else None
    return y, month, day


# ----------------------------------------------------------------------------------------------------------------------
# PubMed search
# ----------------------------------------------------------------------------------------------------------------------
def _esummary_doi(rec: dict) -> str:
    for a in rec.get("articleids", []) or []:
        if a.get("idtype") == "doi" and a.get("value"):
            return a["value"]
    eloc = rec.get("elocationid") or ""
    return eloc.replace("doi:", "").strip() if eloc.startswith("doi:") else ""


@tool
def pubmed_search(maxdate: str | None = None, blocked: Iterable[str] | None = None, block_cdsr: bool = False) -> Tool:
    block = _block_set(blocked)

    async def execute(query: str, max_results: int = 5) -> str:
        """Search PubMed and return matching records: PMID, date, journal, DOI, publication types and title (no abstracts).

        Use PubMed syntax, for example: (statins[tiab] AND "heart failure"[tiab]) AND (randomized controlled trial[pt] OR systematic review[pt]).
        Results are ordered by relevance. Call pubmed_fetch with the PMIDs to read the abstracts.

        Args:
            query: A PubMed search query; field tags such as [tiab], [pt], [mh] and [ta] are allowed.
            max_results: Number of records to return, 1 to 8.
        """
        n = max(1, min(int(max_results), MAX_SEARCH_RESULTS))
        query = (query or "").strip()
        if not query:
            raise ToolError("query must not be empty")
        term = f"({query}) NOT \"{CDSR}\"[ta]" if block_cdsr else query
        params = {**_ncbi_params(), "db": "pubmed", "term": term, "retmode": "json", "sort": "relevance",
                  "retmax": min(n + len(block), 20)}
        if maxdate:
            md = _parse_maxdate(maxdate)
            params.update({"datetype": "pdat", "mindate": "1800/01/01", "maxdate": md.strftime("%Y/%m/%d")})
        data = json.loads(await _get("PubMed search", f"{EUTILS}/esearch.fcgi", params, _NCBI))
        res = data.get("esearchresult", {})
        if "ERROR" in res or "error" in data:
            raise ToolError("PubMed could not parse this query. Check the syntax and try again.")
        ids = [i for i in res.get("idlist", []) if i not in block][:n]
        notes = []
        if res.get("errorlist", {}).get("phrasesnotfound"):
            notes.append("phrases not found: " + "; ".join(res["errorlist"]["phrasesnotfound"][:5]))
        if not ids:
            return f"{_id_line([])}\nPubMed: no records matched this query." + (f" ({'; '.join(notes)})" if notes else "")
        summ = json.loads(await _get("PubMed summary", f"{EUTILS}/esummary.fcgi",
                                     {**_ncbi_params(), "db": "pubmed", "id": ",".join(ids), "retmode": "json"}, _NCBI))
        result = summ.get("result", {})
        lines, header = [], []
        for k, pmid in enumerate(ids, 1):
            rec = result.get(pmid) or {}
            doi = _esummary_doi(rec)
            if _is_blocked(block, pmid, doi):
                continue
            header.append(f"PMID:{pmid}")
            if doi:
                header.append(f"DOI:{doi}")
            types = "; ".join(rec.get("pubtype", []) or [])
            lines.append(f"{k}. PMID {pmid} | {rec.get('pubdate', '')} | {rec.get('source', '')} | "
                         f"DOI {doi or '-'} | {types or '-'}\n   {html.unescape(rec.get('title', '') or '')}")
        count = res.get("count", "?")
        head = f"PubMed: {count} records match; showing {len(lines)} by relevance." + (f" ({'; '.join(notes)})" if notes else "")
        return "\n".join([_id_line(header), head, *lines])

    return execute


# ----------------------------------------------------------------------------------------------------------------------
# PubMed fetch
# ----------------------------------------------------------------------------------------------------------------------
def _text(el: ET.Element | None) -> str:
    return html.unescape("".join(el.itertext())).strip() if el is not None else ""


def _article_date(art: ET.Element) -> tuple[int | None, int | None, int | None]:
    """Earliest available publication date: electronic ArticleDate or the journal issue PubDate."""
    cands = []
    for el in art.findall("./Article/ArticleDate"):
        y, m, d = (_text(el.find(t)) for t in ("Year", "Month", "Day"))
        if y.isdigit():
            cands.append((int(y), int(m) if m.isdigit() else None, int(d) if d.isdigit() else None))
    pub = art.find("./Article/Journal/JournalIssue/PubDate")
    if pub is not None:
        y, m, d = (_text(pub.find(t)) for t in ("Year", "Month", "Day"))
        if y.isdigit():
            month = (_MONTHS.get(m[:3].lower()) if m and m[:1].isalpha() else (int(m) if m.isdigit() else None))
            cands.append((int(y), month, int(d) if d.isdigit() else None))
        else:
            cands.append(_ymd_from_text(_text(pub.find("MedlineDate"))))
    cands = [c for c in cands if c[0]]
    return min(cands, key=lambda c: (c[0], c[1] or 0, c[2] or 0)) if cands else (None, None, None)


def _format_record(art: ET.Element) -> tuple[str, str, str, tuple[int | None, int | None, int | None], str]:
    """Returns (pmid, doi, journal, (y, m, d), formatted text) for one PubmedArticle."""
    cit = art.find("MedlineCitation")
    pmid = _text(cit.find("PMID")) if cit is not None else ""
    article = cit.find("Article") if cit is not None else None
    title = _text(article.find("ArticleTitle")) if article is not None else ""
    journal = _text(article.find("Journal/Title")) if article is not None else ""
    abbrev = _text(article.find("Journal/ISOAbbreviation")) if article is not None else ""
    doi = ""
    for el in art.findall("./PubmedData/ArticleIdList/ArticleId"):
        if el.get("IdType") == "doi":
            doi = _text(el)
    if not doi and article is not None:
        for el in article.findall("ELocationID"):
            if el.get("EIdType") == "doi":
                doi = _text(el)
    types = [_text(t) for t in (article.findall("PublicationTypeList/PublicationType") if article is not None else [])]
    y, m, d = _article_date(cit) if cit is not None else (None, None, None)
    when = "-".join(f"{p:02d}" if i else str(p) for i, p in enumerate((y, m, d)) if p)
    parts = []
    for ab in (article.findall("Abstract/AbstractText") if article is not None else []):
        label = ab.get("Label")
        txt = _text(ab)
        parts.append(f"{label}: {txt}" if label else txt)
    abstract = "\n".join(parts) or "(no abstract available)"
    if len(abstract) > ABSTRACT_CHARS:
        abstract = abstract[:ABSTRACT_CHARS].rstrip() + " [truncated]"
    text = (f"PMID {pmid} | {when or '-'} | {abbrev or journal or '-'} | DOI {doi or '-'} | {'; '.join(types) or '-'}\n"
            f"TITLE: {title}\nABSTRACT: {abstract}")
    return pmid, doi, abbrev or journal, (y, m, d), text


@tool(max_output=FETCH_MAX_OUTPUT)
def pubmed_fetch(maxdate: str | None = None, blocked: Iterable[str] | None = None, block_cdsr: bool = False) -> Tool:
    block = _block_set(blocked)
    md = _parse_maxdate(maxdate)

    async def execute(pmids: str) -> str:
        """Fetch PubMed records by PMID and return title, journal, date, publication types, DOI and the full abstract.

        Args:
            pmids: One to three PMIDs separated by commas or spaces, for example "42389948, 38112233".
        """
        wanted: list[str] = []
        for p in re.findall(r"\d{1,9}", str(pmids or "")):
            if p not in wanted:
                wanted.append(p)
        if not wanted:
            raise ToolError("pmids must contain at least one PMID (a number of up to 8 digits)")
        notes = []
        if len(wanted) > MAX_FETCH_PMIDS:
            notes.append(f"only the first {MAX_FETCH_PMIDS} PMIDs were fetched")
            wanted = wanted[:MAX_FETCH_PMIDS]
        unavailable = [p for p in wanted if p in block]
        fetch = [p for p in wanted if p not in block]
        records: list[str] = []
        header: list[str] = []
        found: set[str] = set()
        if fetch:
            xml_text = await _get("PubMed fetch", f"{EUTILS}/efetch.fcgi",
                                  {**_ncbi_params(), "db": "pubmed", "id": ",".join(fetch), "retmode": "xml"}, _NCBI)
            try:
                root = ET.fromstring(xml_text)
            except ET.ParseError:
                raise ToolError("PubMed fetch returned an unreadable response. Try again.")
            for art in root.findall("PubmedArticle"):
                pmid, doi, journal, (y, m, d), text = _format_record(art)
                found.add(pmid)
                if _is_blocked(block, pmid, doi) or _after(y, m, d, md) or (block_cdsr and CDSR.lower() in journal.lower()):
                    unavailable.append(pmid)
                    continue
                header.append(f"PMID:{pmid}")
                if doi:
                    header.append(f"DOI:{doi}")
                records.append(text)
        missing = [p for p in fetch if p not in found]
        if missing:
            notes.append("no PubMed record for PMID " + ", ".join(missing))
        if unavailable:
            notes.append("not available in this condition: PMID " + ", ".join(dict.fromkeys(unavailable)))
        body = "\n\n".join(records) if records else "No records returned."
        note = f"\nNOTE: {'; '.join(notes)}" if notes else ""
        return f"{_id_line(header)}\n{body}{note}"

    return execute


# ----------------------------------------------------------------------------------------------------------------------
# Europe PMC search
# ----------------------------------------------------------------------------------------------------------------------
_TAG_RE = re.compile(r"<[^>]+>")


@tool
def europepmc_search(maxdate: str | None = None, blocked: Iterable[str] | None = None, block_cdsr: bool = False) -> Tool:
    block = _block_set(blocked)
    md = _parse_maxdate(maxdate)

    async def execute(query: str, page_size: int = 5) -> str:
        """Search Europe PMC (PubMed records, preprints and more) and return identifiers, source, journal, year, title and the start of each abstract.

        Use Europe PMC syntax, for example: "heart failure" AND sacubitril AND (PUB_TYPE:"Review" OR PUB_TYPE:"Randomized Controlled Trial").
        Results are ordered by relevance. For PubMed records, pubmed_fetch gives the full abstract.

        Args:
            query: A Europe PMC search query.
            page_size: Number of results to return, 1 to 8.
        """
        n = max(1, min(int(page_size), MAX_SEARCH_RESULTS))
        query = (query or "").strip()
        if not query:
            raise ToolError("query must not be empty")
        q = query
        if md:
            q = f"({q}) AND FIRST_PDATE:[1800-01-01 TO {md.isoformat()}]"
        if block_cdsr:
            q = f"({q}) NOT JOURNAL:\"{CDSR}\""
        params = {"query": q, "format": "json", "resultType": "core", "pageSize": min(n + len(block), 25)}
        data = json.loads(await _get("Europe PMC search", f"{EPMC}/search", params, _EPMC))
        hits = []
        for h in data.get("resultList", {}).get("result", []):
            pmid, doi = str(h.get("pmid") or ""), h.get("doi") or ""
            y, m, d = _ymd_from_text(h.get("firstPublicationDate") or h.get("pubYear") or "")
            if _is_blocked(block, pmid, doi) or _after(y, m, d, md):
                continue
            if block_cdsr and CDSR.lower() in (h.get("journalTitle") or "").lower():
                continue
            hits.append(h)
            if len(hits) >= n:
                break
        if not hits:
            return f"{_id_line([])}\nEurope PMC: no records matched this query."
        header, lines = [], []
        for k, h in enumerate(hits, 1):
            pmid, doi = str(h.get("pmid") or ""), h.get("doi") or ""
            if pmid:
                header.append(f"PMID:{pmid}")
            if doi:
                header.append(f"DOI:{doi}")
            if not pmid and not doi:
                header.append(f"EPMC:{h.get('source', '')}:{h.get('id', '')}")
            types = "; ".join((h.get("pubTypeList") or {}).get("pubType", []) or [])
            abstract = html.unescape(_TAG_RE.sub("", h.get("abstractText") or "")).strip() or "(no abstract)"
            if len(abstract) > EPMC_ABSTRACT_CHARS:
                abstract = abstract[:EPMC_ABSTRACT_CHARS].rstrip() + " [truncated; use pubmed_fetch for the full abstract]"
            lines.append(f"{k}. PMID {pmid or '-'} | DOI {doi or '-'} | {h.get('source', '')}:{h.get('id', '')} | "
                         f"{h.get('pubYear', '')} | {h.get('journalTitle', '') or '-'} | {types or '-'}\n"
                         f"   TITLE: {html.unescape(h.get('title', '') or '')}\n   ABSTRACT: {abstract}")
        head = f"Europe PMC: {data.get('hitCount', '?')} records match; showing {len(hits)} by relevance."
        return "\n".join([_id_line(header), head, *lines])

    return execute


# ----------------------------------------------------------------------------------------------------------------------
# Helpers for the harness and the audit
# ----------------------------------------------------------------------------------------------------------------------
def make_tools(maxdate: str | None = None, blocked: Iterable[str] | None = None, block_cdsr: bool = False) -> list[Tool]:
    """The identical tool set for every model; Clean-room restrictions are the only per-sample variation."""
    kw = dict(maxdate=maxdate, blocked=blocked, block_cdsr=block_cdsr)
    return [pubmed_search(**kw), pubmed_fetch(**kw), europepmc_search(**kw)]


def retrieved_identifiers(messages: Iterable[ChatMessage]) -> list[str]:
    """Identifier tokens (PMID:n, DOI:x, EPMC:src:id) from the RETRIEVED_IDS lines of this session's tool results."""
    seen: dict[str, None] = {}
    for m in messages:
        if isinstance(m, ChatMessageTool) and m.function in TOOL_NAMES and not m.error:
            for line in (m.text or "").splitlines():
                if line.startswith(ID_LINE):
                    for tok in line[len(ID_LINE):].split():
                        if tok != "none":
                            seen.setdefault(tok, None)
    return list(seen)


def cited_identifiers(answer: str) -> list[str]:
    """PMIDs (7 or 8 digits) and DOIs that an answer text cites, as PMID:n and DOI:x tokens."""
    out: dict[str, None] = {}
    for doi in DOI_RE.findall(answer or ""):
        out.setdefault(f"DOI:{clean_doi(doi)}", None)
    stripped = DOI_RE.sub(" ", answer or "")
    for pmid in PMID_RE.findall(stripped):
        out.setdefault(f"PMID:{pmid}", None)
    return list(out)


def unretrieved_citations(cited: Iterable[str], retrieved: Iterable[str]) -> list[str]:
    """Cited identifiers that no tool result of the session contained (DOIs compared case-insensitively)."""
    have = {t.lower() for t in retrieved}
    return [c for c in cited if c.lower() not in have]
