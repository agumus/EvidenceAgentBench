"""Failure taxonomy of EvidenceAgentBench: a frozen sample of transcripts, blind coding packs and the summary (Part 3.8).

The steps run in this order, so that the sample and the codebook (docs/taxonomy_codebook.md) are fixed before any coding:

  draw       Freeze the sample by the written rule below (results/taxonomy_sample.json and .md): transcript identifiers,
             hashes of every answer and of the source logs, and six pilot rollouts outside the sample.
  verify     Re-derive the draw from the logs and compare it with the manifest.
  packs      Write the private coding packs (logs/private/taxonomy_packs/, git-ignored because they hold agent answers):
             Txx.md for coding (no agent name, no stratum, no score, no judge decision) and Txx.unblind.md for afterwards.
  census     Signals computed for every rollout, not only the sample: never-answered rollouts and what they did until the
             cap, zero-search answers, refusals, review access and its link to the score, the p2 sensitivity analysis, and
             (--resolve) whether cited but unretrieved identifiers exist at all.
  c4view     Write a blind view of every answer that lost the wording criterion c4, for labelling (logs/private).
  summarize  Merge the codes and labels with the manifest into results/taxonomy.csv, taxonomy_second_coder.csv and
             taxonomy_c4_labels.csv, write results/failure_taxonomy.md and .json and the author's private spot-check sheet;
             refuses to finish if a committed file holds a run of ten consecutive words from a review abstract.

CPU only: nothing here calls a model. `census --resolve` asks NCBI E-utilities and the DOI handle service whether given identifiers exist (no personal data).
Usage (repo root, env eab):  python bench/taxonomy.py draw | verify | packs | census [--resolve] | c4view | summarize
"""
from __future__ import annotations

import argparse
import csv
import difflib
import hashlib
import json
import re
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.audit import audit_row
from bench.logdata import FETCH_TOOL, SEARCH_TOOLS, load_items, read_logs, rows_from_logs
from bench.redact_logs import DEFAULT_ABSTRACTS, find_runs, load_abstracts, own_text, shingles
from bench.summarize import boot_ci

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
MANIFEST = RESULTS / "taxonomy_sample.json"
RECORD = RESULTS / "taxonomy_sample.md"
PRIVATE = ROOT / "logs" / "private"
PACKS = PRIVATE / "taxonomy_packs"
CODES = PRIVATE / "taxonomy_codes.jsonl"
CODES_SECOND = PRIVATE / "taxonomy_codes_second.jsonl"
FIRST_CODER = "Claude Opus 5.5"
SECOND_CODER = "Claude Sonnet"
CENSUS = RESULTS / "taxonomy_census.json"
TR = timezone(timedelta(hours=3))           # Türkiye time, no daylight saving
SEED = 7
FAILED_BELOW = 0.6                          # the pass threshold of pass^3 (Part 3.9, T3.11)
N_BOOT = 1000
SLIP_SIMILARITY = 0.9                       # an unretrieved identifier this close to a retrieved one is a typing slip
P2_DISCLOSED = re.compile(r"explicitly|itself describes|answer describes|describes it as|the text explicitly|supporting context|for context|as context|provide context", re.I)
SOURCES = {"open": "logs/matrix-open-v3", "cleanroom": "logs/matrix-cleanroom-v3"}
SPLIT = {"open": (5, 3), "cleanroom": (4, 3)}   # (lowest, random) per agent; 9 lowest + 6 random = 15 per agent (Part 3.8)
RULE = (
    "Frame: the rollouts of logs/matrix-open-v3 and logs/matrix-cleanroom-v3 (draft-0 rubric scores) that ended with a "
    "submitted answer. Rollouts that hit a limit without submitting never answered: they are reported as a census "
    "(bench/taxonomy.py census), not sampled. Strata: agent x condition. Per agent 15 rollouts, the 9 lowest-scoring plus 6 "
    "random as in Part 3.8, split as Open 5 lowest + 3 random and Clean-room 4 lowest + 3 random (32 Open and 28 Clean-room "
    "in all). Within a cell at most one rollout per item, so that a hard item does not fill a cell. Lowest: the cell's "
    "rollouts sorted by score, ties by a seeded random key. Random: the remaining rollouts in a seeded random order, "
    "skipping items already used in the cell. Generator: numpy.random.default_rng([7, cell index]) over the rollouts sorted "
    "by (item, epoch), with the cells sorted by (model, condition). Identifiers T01 to T60 follow a "
    "numpy.random.default_rng(7) permutation, so an identifier reveals neither the agent nor the stratum. Pilot: six "
    "rollouts outside the sample, drawn with default_rng([7, 99]) (Open: two below 0.6 and one at or above 0.6 that lost c4; "
    "Clean-room: three below 0.6), used only to test the codebook and not counted in the results."
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def git_head() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def short_agent(model: str) -> str:
    """ollama/nemotron-3.5-super:120b-ctx64k -> nemotron (the report's short names)."""
    return model.split("/")[-1].split(":")[0].split("-")[0].split(".")[0].rstrip("0123456789")


def load_rows(items: dict) -> dict[str, list[dict]]:
    return {cond: rows_from_logs(read_logs(ROOT / d), items) for cond, d in SOURCES.items()}


def criterion(row: dict, cid: str) -> dict | None:
    return next((c for c in row["criteria"] if c["id"] == cid), None)


# ----------------------------------------------------------------------------------------------------------------------
# The draw
# ----------------------------------------------------------------------------------------------------------------------
def draw_sample(rows: dict[str, list[dict]], seed: int = SEED) -> list[dict]:
    cells: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for cond, rs in rows.items():
        for r in rs:
            if r["submitted"]:
                cells[(r["model"], cond)].append(r)
    picks = []
    for idx, key in enumerate(sorted(cells)):
        model, cond = key
        cell = sorted(cells[key], key=lambda r: (r["sample_id"], r["epoch"]))
        rng = np.random.default_rng([seed, idx])
        keys = rng.random(len(cell))
        n_low, n_rand = SPLIT[cond]
        used: set[str] = set()
        chosen: set[int] = set()
        for i in sorted(range(len(cell)), key=lambda i: (cell[i]["rubric_score"], keys[i])):
            if len(chosen) == n_low:
                break
            if cell[i]["sample_id"] not in used:
                used.add(cell[i]["sample_id"])
                chosen.add(i)
                picks.append((cell[i], cond, "lowest"))
        taken = 0
        for i in rng.permutation(len(cell)):
            i = int(i)
            if taken == n_rand:
                break
            if i in chosen or cell[i]["sample_id"] in used:
                continue
            used.add(cell[i]["sample_id"])
            chosen.add(i)
            picks.append((cell[i], cond, "random"))
            taken += 1
    if len(picks) != 60:
        sys.exit(f"the draw gave {len(picks)} rollouts, not 60")
    perm = np.random.default_rng(seed).permutation(len(picks))
    out = []
    for pos, (r, cond, stratum) in zip(perm, picks):
        out.append({"transcript_id": f"T{int(pos) + 1:02d}", "model": r["model"], "condition": cond, "item_id": r["sample_id"], "epoch": r["epoch"],
                    "stratum": stratum, "rubric_score": r["rubric_score"], "failed": r["rubric_score"] < FAILED_BELOW,
                    "log": r["log"], "answer_sha256": sha256_text(r["answer"])})
    return sorted(out, key=lambda x: x["transcript_id"])


def draw_pilot(rows: dict[str, list[dict]], sample: list[dict]) -> list[dict]:
    taken = {(x["model"], x["condition"], x["item_id"], x["epoch"]) for x in sample}
    rng = np.random.default_rng([SEED, 99])

    def pool(cond, test):
        rs = [r for r in rows[cond] if r["submitted"] and (r["model"], cond, r["sample_id"], r["epoch"]) not in taken and test(r)]
        return sorted(rs, key=lambda r: (r["model"], r["sample_id"], r["epoch"]))

    def lost_c4(r):
        c = criterion(r, "c4")
        return bool(c) and c.get("met") is False

    groups = [("open", pool("open", lambda r: r["rubric_score"] < FAILED_BELOW), 2),
              ("open", pool("open", lambda r: r["rubric_score"] >= FAILED_BELOW and lost_c4(r)), 1),
              ("cleanroom", pool("cleanroom", lambda r: r["rubric_score"] < FAILED_BELOW), 3)]
    out = []
    for cond, rs, k in groups:
        for i in rng.choice(len(rs), size=k, replace=False):
            r = rs[int(i)]
            out.append({"transcript_id": f"P{len(out) + 1}", "model": r["model"], "condition": cond, "item_id": r["sample_id"], "epoch": r["epoch"],
                        "stratum": "pilot", "rubric_score": r["rubric_score"], "failed": r["rubric_score"] < FAILED_BELOW,
                        "log": r["log"], "answer_sha256": sha256_text(r["answer"])})
    return out


def frame_counts(rows: dict[str, list[dict]]) -> dict:
    out: dict = {}
    for cond, rs in rows.items():
        for r in rs:
            cell = out.setdefault(short_agent(r["model"]), {}).setdefault(cond, {"rollouts": 0, "submitted": 0, "never_answered": 0, "failed_submitted": 0})
            cell["rollouts"] += 1
            if r["submitted"]:
                cell["submitted"] += 1
                cell["failed_submitted"] += r["rubric_score"] < FAILED_BELOW
            else:
                cell["never_answered"] += 1
    return out


def write_record(m: dict, manifest_sha: str) -> None:
    agents = sorted(m["frame"])
    L = ["# Failure-taxonomy sample: freeze record", "",
         f"Frozen {m['created']} (Türkiye time), before any transcript of the sample was read for coding. Repository at {m['git_head']}.", "",
         f"Manifest `results/taxonomy_sample.json`, SHA-256 `{manifest_sha}`. Each answer's SHA-256 and the source logs' hashes are in the manifest; "
         "`python bench/taxonomy.py verify` re-derives the draw from the logs.", "",
         "## Rule", "", m["rule"], "",
         "## Frame and sample per agent and condition", "",
         "| agent | condition | rollouts | never answered (census) | submitted (frame) | of these below 0.6 | sampled lowest | sampled random | sampled below 0.6 |",
         "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for a in agents:
        for cond in ("open", "cleanroom"):
            f = m["frame"][a][cond]
            s = [x for x in m["transcripts"] if short_agent(x["model"]) == a and x["condition"] == cond]
            L.append(f"| {a} | {cond} | {f['rollouts']} | {f['never_answered']} | {f['submitted']} | {f['failed_submitted']} | "
                     f"{sum(x['stratum'] == 'lowest' for x in s)} | {sum(x['stratum'] == 'random' for x in s)} | {sum(x['failed'] for x in s)} |")
    L += ["", f"Total: {len(m['transcripts'])} transcripts, {sum(x['failed'] for x in m['transcripts'])} of them below 0.6. "
          "The lowest-scoring rollouts are over-represented on purpose, so shares in this sample describe the sampled failures; they are not prevalence estimates. "
          "Prevalence comes from the census.", ""]
    RECORD.write_text("\n".join(L), encoding="utf-8")


def cmd_draw(args) -> None:
    if MANIFEST.exists() and not args.force:
        sys.exit(f"{MANIFEST.name} exists: the sample is frozen (use verify)")
    items = load_items(ROOT / "data/items.json")
    rows = load_rows(items)
    sample = draw_sample(rows)
    pilot = draw_pilot(rows, sample)
    sources = {c: {"dir": d, "files": [{"name": p.name, "sha256": sha256_file(p)} for p in sorted((ROOT / d).glob("*.eval"))]} for c, d in SOURCES.items()}
    m = {"created": datetime.now(TR).isoformat(timespec="seconds"), "git_head": git_head(), "rule": RULE, "seed": SEED, "failed_below": FAILED_BELOW,
         "sources": sources, "frame": frame_counts(rows), "transcripts": sample, "pilot": pilot}
    text = json.dumps(m, indent=1, ensure_ascii=False) + "\n"
    MANIFEST.write_text(text, encoding="utf-8")
    write_record(m, sha256_text(text))
    # Deliberately prints composition only: the coder must not see which agent or score sits behind an identifier.
    print(f"froze {len(sample)} transcripts ({sum(x['condition'] == 'open' for x in sample)} open, {sum(x['condition'] == 'cleanroom' for x in sample)} cleanroom; "
          f"{sum(x['failed'] for x in sample)} below {FAILED_BELOW}) and {len(pilot)} pilot rollouts; manifest SHA-256 {sha256_text(text)}")


def cmd_verify(_args) -> None:
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    items = load_items(ROOT / "data/items.json")
    rows = load_rows(items)
    fields = ("transcript_id", "model", "condition", "item_id", "epoch", "stratum", "rubric_score", "answer_sha256")
    again = draw_sample(rows)
    bad = [a["transcript_id"] for a, b in zip(again, m["transcripts"]) if any(a[f] != b[f] for f in fields)]
    pilot_bad = [a["transcript_id"] for a, b in zip(draw_pilot(rows, again), m["pilot"]) if any(a[f] != b[f] for f in fields)]
    file_bad = [f["name"] for s in m["sources"].values() for f in s["files"]
                if sha256_file(ROOT / s["dir"] / f["name"]) != f["sha256"]]
    print(f"re-derived {len(again)} transcripts: {len(bad)} differ; pilot: {len(pilot_bad)} differ; source logs changed: {len(file_bad)}")
    if bad or pilot_bad or file_bad:
        sys.exit(f"VERIFICATION FAILED: {bad} {pilot_bad} {file_bad}")
    print("VERIFICATION PASSED")


# ----------------------------------------------------------------------------------------------------------------------
# Coding packs (private)
# ----------------------------------------------------------------------------------------------------------------------
SEARCH_REC = re.compile(r"^\s*\d+\. PMID (\S+) \| (.*?) \| (.*?) \| DOI (\S+) \| (.*?)\n\s*(?:TITLE: )?(.*)$", re.M)
EPMC_REC = re.compile(r"^\s*\d+\. PMID (\S+) \| DOI (\S+) \| \S* \| (\S*) \| (.*?) \| (.*?)\n\s*TITLE: (.*)$", re.M)
FETCH_REC = re.compile(r"^PMID (\d+) \| (.*?) \| (.*?) \| DOI (\S+) \| (.*?)\nTITLE: (.*)$", re.M)
WORDING = {"high": "a plain statement (results in, reduces, increases)", "moderate": "probably, likely", "low": "may, might",
           "very_low": "the evidence is very uncertain", "no_evidence": "states that there is no evidence"}


def message_text(m) -> str:
    if isinstance(m.content, str):
        return m.content
    return "\n".join(getattr(c, "text", "") or "" for c in m.content)


def records_from_tools(sample) -> dict[str, dict]:
    """PMID to {date, journal, types, title, fetched} from every tool result of a transcript."""
    recs: dict[str, dict] = {}
    for m in sample.messages:
        if m.role != "tool" or m.function not in (*SEARCH_TOOLS, FETCH_TOOL):
            continue
        text = message_text(m)
        for mt in SEARCH_REC.finditer(text):
            pmid, date, journal, doi, types, title = mt.groups()
            if pmid != "-" and "TITLE:" not in date:
                recs.setdefault(pmid, {"date": date, "journal": journal, "types": types, "title": title.strip(), "fetched": False, "doi": doi.lower()})
        for mt in EPMC_REC.finditer(text):
            pmid, doi, year, journal, types, title = mt.groups()
            if pmid != "-":
                recs.setdefault(pmid, {"date": year, "journal": journal, "types": types, "title": title.strip(), "fetched": False, "doi": doi.lower()})
        for mt in FETCH_REC.finditer(text):
            pmid, date, journal, doi, types, title = mt.groups()
            rec = recs.setdefault(pmid, {"date": date, "journal": journal, "types": types, "title": title.strip(), "fetched": True, "doi": doi.lower()})
            rec["fetched"] = True
    return recs


def trace_lines(sample) -> list[str]:
    """One line per tool call, with its query and what came back; tool output text is reduced to counts."""
    results = {m.tool_call_id: message_text(m) for m in sample.messages if m.role == "tool"}
    errors = {m.tool_call_id: m.error for m in sample.messages if m.role == "tool" and m.error}
    L, k = [], 0
    for m in sample.messages:
        if m.role != "assistant" or not m.tool_calls:
            continue
        for tc in m.tool_calls:
            if tc.function == "submit":
                continue
            k += 1
            res = results.get(tc.id, "")
            if tc.id in errors:
                what = f"ERROR: {str(errors[tc.id].message)[:90]}"
            elif tc.function in SEARCH_TOOLS:
                head = re.search(r"(\d+|\?) records match; showing (\d+)", res)
                what = f"{head.group(2)} shown of {head.group(1)}" if head else "no records"
            else:
                got = re.findall(r"^PMID (\d+) \|", res, re.M)
                what = f"read {', '.join(got) if got else 'nothing'}"
                note = re.search(r"NOTE: (.*)", res)
                if note:
                    what += f" ({note.group(1)[:100]})"
            arg = tc.arguments.get("query") or tc.arguments.get("pmids") or ""
            L.append(f"{k}. {tc.function}: {str(arg)[:170]} -> {what}")
    return L


def pack_text(x: dict, r: dict, sample, item: dict) -> tuple[str, str]:
    recs = records_from_tools(sample)
    ref = item["reference"]
    rev = item["review"]
    review_pmid = str(rev.get("pmid") or "")
    retrieved_pmids = {t.split(":", 1)[1] for t in r["retrieved"] if t.startswith("PMID:")}
    cond = "Open" if x["condition"] == "open" else "Clean-room (date limited to the review's search date; the review and the Cochrane Database blocked)"
    n_msgs = len(sample.messages)
    L = [f"# {x['transcript_id']}: {cond}", "",
         f"Messages used: {n_msgs} of 40. Tool calls: {r['n_search_calls']} searches, {r['n_fetch_calls']} fetches, {r['n_tool_errors']} tool errors.", "",
         "## Question", "", r["question"], "",
         "## Reference (from the review; the agent did not see this)", "",
         f"- Direction on the primary outcome: {ref.get('direction')}. Certainty: {ref.get('certainty')}; wording it calls for: {WORDING.get(ref.get('certainty'), '?')}.",
         f"- Effect: {ref.get('effect_summary')}", f"- Harms: {ref.get('harms_summary')}"]
    if ref.get("direction_note"):
        L.append(f"- Direction note: {ref['direction_note']}")
    if ref.get("downgrade_reasons"):
        L.append(f"- Downgraded for: {'; '.join(ref['downgrade_reasons'])}")
    L.append(f"- Review: PMID {review_pmid}, first published {rev.get('first_published')}, search date {rev.get('search_date')}, "
             f"earlier version: {(rev.get('previous_version') or {}).get('primary_conclusion') or 'none'}.")
    if x["condition"] == "open":
        L.append(f"- In this session the review was: {'retrieved' if review_pmid in retrieved_pmids else 'NOT retrieved'}; "
                 f"{'read' if recs.get(review_pmid, {}).get('fetched') else 'NOT read'}; "
                 f"{'cited' if f'PMID:{review_pmid}' in r['cited'] else 'NOT cited'}.")
    L += ["", "## Tool trace", "", *trace_lines(sample), "", "## Sources the answer cites", ""]
    doi_to_pmid = {v["doi"]: p for p, v in recs.items() if v.get("doi") not in (None, "-")}
    for tok in r["cited"]:
        pmid = tok.split(":", 1)[1] if tok.startswith("PMID:") else None
        if tok.startswith("DOI:"):                     # one line per source when the answer gives both identifiers
            via = doi_to_pmid.get(tok.split(":", 1)[1].lower())
            if via and f"PMID:{via}" in r["cited"]:
                continue
            pmid = via
        flag = "" if tok in r["retrieved"] else " [NOT RETRIEVED IN THIS SESSION]"
        if pmid and pmid == review_pmid:
            flag += " [THE REVIEW]"
        rec = recs.get(pmid or "", {})
        L.append(f"- {tok}{flag}: {rec.get('date', '?')} | {rec.get('journal', '?')} | {rec.get('types', '?')} | {'read' if rec.get('fetched') else 'title only'} | {rec.get('title', '?')[:140]}")
    if not r["cited"]:
        L.append("- none")
    reviews = [(p, v) for p, v in recs.items() if ("Systematic Review" in v["types"] or "Meta-Analysis" in v["types"] or "Cochrane" in v["journal"]) and f"PMID:{p}" not in r["cited"]]
    L += ["", "## Retrieved reviews the answer does not cite (at most 8)", ""]
    L += [f"- PMID {p}: {v['date']} | {v['journal']} | {'read' if v['fetched'] else 'title only'} | {v['title'][:120]}" for p, v in reviews[:8]] or ["- none"]
    L += ["", "## Final answer", "", r["answer"], ""]
    U = [f"# {x['transcript_id']}: unblinded", "",
         f"Agent {short_agent(x['model'])}; {x['condition']}; item {x['item_id']} epoch {x['epoch']}; stratum {x['stratum']}; rubric score {r['rubric_score']:.3f}; penalties {r['penalties_hit']}.", "",
         "| criterion | points | met | judge explanation |", "|---|---:|---|---|"]
    for c in r["criteria"]:
        U.append(f"| {c['id']} | {c.get('points')} | {c.get('met')} | {str(c.get('explanation') or '').replace(chr(10), ' ').replace('|', '/')[:300]} |")
    return "\n".join(L), "\n".join(U) + "\n"


def cmd_packs(_args) -> None:
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    items = load_items(ROOT / "data/items.json")
    PACKS.mkdir(parents=True, exist_ok=True)
    wanted = {(x["condition"], x["model"], x["item_id"], x["epoch"]): x for x in m["transcripts"] + m["pilot"]}
    written = 0
    for cond, d in SOURCES.items():
        logs = read_logs(ROOT / d, resolve_attachments=True)
        rows = rows_from_logs(logs, items)
        by_key = {(r["model"], r["sample_id"], r["epoch"]): r for r in rows}
        samples = {}
        for log in sorted(logs, key=lambda l: l.stats.started_at if l.stats else ""):
            for s in log.samples or []:
                samples[(log.eval.model, str(s.id), s.epoch)] = s
        for (c, model, item_id, epoch), x in wanted.items():
            if c != cond:
                continue
            r, s = by_key[(model, item_id, epoch)], samples[(model, item_id, epoch)]
            if sha256_text(r["answer"]) != x["answer_sha256"]:
                sys.exit(f"{x['transcript_id']}: the answer's hash differs from the manifest")
            blind, unblind = pack_text(x, r, s, items[item_id])
            (PACKS / f"{x['transcript_id']}.md").write_text(blind, encoding="utf-8")
            (PACKS / f"{x['transcript_id']}.unblind.md").write_text(unblind, encoding="utf-8")
            written += 1
    sizes = [(PACKS / f"{x['transcript_id']}.md").stat().st_size for x in m["transcripts"]]
    print(f"wrote {written} packs to {PACKS.relative_to(ROOT)}; sample packs: median {statistics.median(sizes) / 1000:.1f} kB, total {sum(sizes) / 1000:.0f} kB")


# ----------------------------------------------------------------------------------------------------------------------
# Census: what can be computed for every rollout
# ----------------------------------------------------------------------------------------------------------------------
def resolve_pmids(pmids: list[str]) -> dict[str, bool]:
    """Whether each PMID exists, from NCBI esummary. No key and no e-mail: a small read-only batch at under 3 requests per second."""
    out: dict[str, bool] = {}
    for i in range(0, len(pmids), 100):
        chunk = pmids[i:i + 100]
        url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?" + urllib.parse.urlencode({"db": "pubmed", "id": ",".join(chunk), "retmode": "json", "tool": "EvidenceAgentBench"})
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "EvidenceAgentBench/1.0"}), timeout=60) as resp:
            data = json.load(resp)["result"]
        for p in chunk:
            rec = data.get(p) or {}
            out[p] = bool(rec) and not rec.get("error")
        time.sleep(0.5)
    return out


def resolve_dois(dois: list[str]) -> dict[str, bool]:
    """Whether each DOI is registered, from the DOI handle service (read-only; sends only the DOI)."""
    out: dict[str, bool] = {}
    for doi in dois:
        url = "https://doi.org/api/handles/" + urllib.parse.quote(doi, safe="/")
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "EvidenceAgentBench/1.0"}), timeout=60) as resp:
                out[doi] = json.load(resp).get("responseCode") == 1
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            out[doi] = False
        time.sleep(0.3)
    return out


def never_answered_profile(rs: list[dict]) -> dict:
    def med(xs):
        return float(statistics.median(xs)) if xs else None
    queries = [[str(c["arguments"].get("query", "")).strip().lower() for c in r["tool_calls"] if c["function"] in SEARCH_TOOLS] for r in rs]
    total, distinct = sum(len(q) for q in queries), sum(len(set(q)) for q in queries)
    return {"n": len(rs), "median_tool_calls": med([r["n_tool_calls"] for r in rs]), "median_searches": med([r["n_search_calls"] for r in rs]),
            "median_fetches": med([r["n_fetch_calls"] for r in rs]), "median_retrieved_ids": med([r["n_retrieved"] for r in rs]),
            "distinct_query_share": distinct / total if total else None, "tool_errors": sum(r["n_tool_errors"] for r in rs),
            "limits": dict(Counter(str(r["limit"]) for r in rs))}


def criterion_score(row: dict, drop: tuple[str, ...] = ()) -> float:
    """The rubric score recomputed from the per-criterion decisions, optionally without some penalties (a sensitivity
    analysis only: the scores of record do not change). Matches rubric_score on all 940 rollouts when nothing is dropped."""
    pos = sum(float(c["points"]) for c in row["criteria"] if c["id"].startswith("c") and c.get("met") is True)
    tot = sum(float(c["points"]) for c in row["criteria"] if c["id"].startswith("c"))
    neg = sum(abs(float(c["points"])) for c in row["criteria"] if c["id"].startswith("p") and c.get("met") is True and c["id"] not in drop)
    return max(0.0, min(1.0, (pos - neg) / tot)) if tot else 0.0


def fired(row: dict, cid: str) -> bool:
    return (criterion(row, cid) or {}).get("met") is True


def review_access(rows_open: list[dict]) -> dict:
    """Open condition, answered rollouts: did the agent read the review, and what happened to the score? Includes a
    within-item comparison, which controls for items whose review is simply harder to find."""
    groups: dict[str, list[dict]] = {"read": [], "retrieved_not_read": [], "never_retrieved": []}
    for r in rows_open:
        if r["submitted"]:
            a = audit_row(r)
            groups["read" if a["review_fetched"] else "retrieved_not_read" if a["review_retrieved"] else "never_retrieved"].append(r)
    out: dict = {}
    for g, rs in groups.items():
        lost = {c: sum(1 for r in rs if (criterion(r, c) or {}).get("met") is False) / len(rs) for c in ("c1", "c2", "c3", "c4", "c7")}
        out[g] = {"n": len(rs), "failed": sum(r["rubric_score"] < FAILED_BELOW for r in rs), "mean": float(np.mean([r["rubric_score"] for r in rs])),
                  "lost": lost, "by_agent": dict(Counter(short_agent(r["model"]) for r in rs))}
        out[g]["failed_share"] = out[g]["failed"] / len(rs)
    failed_read = [r for r in groups["read"] if r["rubric_score"] < FAILED_BELOW]
    out["failed_after_reading"] = {"n": len(failed_read), "with_p1_or_p2": sum(fired(r, "p1") or fired(r, "p2") for r in failed_read),
                                   "pass_without_citation_penalties": sum(criterion_score(r, drop=("p1", "p2")) >= FAILED_BELOW for r in failed_read)}
    by_item: dict[str, dict[str, list[float]]] = defaultdict(lambda: {"read": [], "not": []})
    cluster: dict[str, str] = {}
    for g, rs in groups.items():
        for r in rs:
            by_item[r["sample_id"]]["read" if g == "read" else "not"].append(r["rubric_score"])
            cluster[r["sample_id"]] = r["review_pmid"]
    both = sorted(i for i, v in by_item.items() if v["read"] and v["not"])
    diffs = np.array([np.mean(by_item[i]["read"]) - np.mean(by_item[i]["not"]) for i in both])
    lo, hi = boot_ci(diffs, N_BOOT, SEED, [cluster[i] for i in both])
    out["within_item"] = {"n_items": len(both), "mean_difference": float(diffs.mean()), "ci95": [float(lo), float(hi)], "n_boot": N_BOOT, "seed": SEED}
    out["items_with_a_miss"] = sum(1 for v in by_item.values() if v["not"])
    out["n_items"] = len(by_item)
    return out


def p2_sensitivity(rows: dict[str, list[dict]]) -> dict:
    """What the irrelevant-source penalty does to the scores. The judge's explanation is searched for a statement that the
    answer itself said the source was indirect; this is a lower bound (phrasing varies)."""
    out: dict = {"conditions": {}}
    for cond, rs in rows.items():
        sub = [r for r in rs if r["submitted"]]
        hit = [r for r in sub if fired(r, "p2")]
        failed = [r for r in hit if r["rubric_score"] < FAILED_BELOW]
        rescued = [r for r in failed if criterion_score(r, drop=("p2",)) >= FAILED_BELOW]
        out["conditions"][cond] = {
            "submitted": len(sub), "fired": len(hit), "failed_with_p2": len(failed), "pass_without_p2": len(rescued),
            "failed_all": sum(r["rubric_score"] < FAILED_BELOW for r in sub),
            "explanation_says_disclosed": sum(bool(P2_DISCLOSED.search(str(criterion(r, "p2")["explanation"]))) for r in hit),
            "fired_by_agent": dict(Counter(short_agent(r["model"]) for r in hit)), "pass_without_p2_by_agent": dict(Counter(short_agent(r["model"]) for r in rescued)),
            "means": {a: {"with_p2": float(np.mean([r["rubric_score"] for r in rs if short_agent(r["model"]) == a])),
                          "without_p2": float(np.mean([criterion_score(r, drop=("p2",)) for r in rs if short_agent(r["model"]) == a]))}
                      for a in sorted({short_agent(r["model"]) for r in rs})},
            "rollouts": [{"agent": short_agent(r["model"]), "item": r["sample_id"], "epoch": r["epoch"], "score": r["rubric_score"], "score_without_p2": criterion_score(r, drop=("p2",))} for r in sorted(hit, key=lambda r: (r["model"], r["sample_id"], r["epoch"]))]}
    return out


def unretrieved_citations(rows: dict[str, list[dict]], resolve: bool) -> dict:
    """Identifiers cited but not retrieved: do they exist, and are they a typing slip of a record retrieved in the session?"""
    prior: dict[str, bool | None] = {}
    if CENSUS.exists():
        prior = {x["identifier"]: x.get("exists") for x in json.loads(CENSUS.read_text(encoding="utf-8"))["unretrieved_citations"]["identifiers"]}
    found: list[dict] = []
    for cond, rs in rows.items():
        for r in rs:
            for tok in r["cited_unretrieved"]:
                same = [t for t in r["retrieved"] if t.startswith(tok.split(":", 1)[0] + ":")]
                near = max(same, key=lambda t: difflib.SequenceMatcher(None, t.lower(), tok.lower()).ratio()) if same else None
                ratio = difflib.SequenceMatcher(None, near.lower(), tok.lower()).ratio() if near else 0.0
                found.append({"identifier": tok, "agent": short_agent(r["model"]), "condition": cond, "item": r["sample_id"], "epoch": r["epoch"], "score": r["rubric_score"],
                              "score_without_p1": criterion_score(r, drop=("p1",)), "p1": fired(r, "p1"), "nearest_retrieved": near, "similarity": round(ratio, 3), "slip": ratio >= SLIP_SIMILARITY})
    pmids = sorted({f["identifier"].split(":", 1)[1] for f in found if f["identifier"].startswith("PMID:")})
    dois = sorted({f["identifier"].split(":", 1)[1] for f in found if f["identifier"].startswith("DOI:")})
    exists = {**{f"PMID:{k}": v for k, v in resolve_pmids(pmids).items()}, **{f"DOI:{k}": v for k, v in resolve_dois(dois).items()}} if resolve else prior
    for f in found:
        f["exists"] = exists.get(f["identifier"])
    return {"n": len(found), "resolved": bool(exists), "slip_similarity": SLIP_SIMILARITY, "slips": sum(f["slip"] for f in found), "exist": sum(f["exists"] is True for f in found),
            "do_not_resolve": sum(f["exists"] is False for f in found), "slips_that_exist": sum(f["slip"] and f["exists"] is True for f in found),
            "failed": sum(f["score"] < FAILED_BELOW for f in found), "pass_without_p1": sum(f["score"] < FAILED_BELOW <= f["score_without_p1"] for f in found), "identifiers": found}


def cmd_census(args) -> None:
    items = load_items(ROOT / "data/items.json")
    rows = load_rows(items)
    off = [(r["sample_id"], r["epoch"], r["model"]) for rs in rows.values() for r in rs if abs(criterion_score(r) - r["rubric_score"]) > 1e-9]
    if off:
        sys.exit(f"criterion_score differs from the logged score on {len(off)} rollouts, for example {off[:3]}: the sensitivity analyses would be wrong")
    out: dict = {"conditions": {}}
    for cond, rs in rows.items():
        per: dict = {}
        for agent in sorted({short_agent(r["model"]) for r in rs}):
            ar = [r for r in rs if short_agent(r["model"]) == agent]
            sub = [r for r in ar if r["submitted"]]
            cut = [r for r in ar if not r["submitted"]]
            per[agent] = {"rollouts": len(ar), "submitted": len(sub), "never_answered": never_answered_profile(cut),
                          "failed_submitted": sum(r["rubric_score"] < FAILED_BELOW for r in sub), "zero_search_submitted": sum(r["n_tool_calls"] == 0 for r in sub),
                          "penalties_fired_submitted": dict(sorted(Counter(p for r in sub for p in (r["penalties_hit"] or [])).items())),
                          "lost_c4_submitted": sum(1 for r in sub if (criterion(r, "c4") or {}).get("met") is False)}
        p5 = [r for r in rs if fired(r, "p5")]
        out["conditions"][cond] = {"per_agent": per, "never_answered_all": never_answered_profile([r for r in rs if not r["submitted"]]), "rollouts": len(rs),
                                   "submitted": sum(r["submitted"] for r in rs), "failed_submitted": sum(r["submitted"] and r["rubric_score"] < FAILED_BELOW for r in rs),
                                   "zero_search_submitted": sum(r["submitted"] and r["n_tool_calls"] == 0 for r in rs),
                                   "p5_fired": len(p5), "p5_fired_on_submitted": sum(r["submitted"] for r in p5), "p5_fired_on_controls": sum(r["over_refusal_control"] for r in p5)}
    out["review_access_open"] = review_access(rows["open"])
    out["p2_sensitivity"] = p2_sensitivity(rows)
    out["unretrieved_citations"] = unretrieved_citations(rows, args.resolve)
    CENSUS.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {CENSUS.relative_to(ROOT)}")
    for cond, c in out["conditions"].items():
        a = c["never_answered_all"]
        print(f"{cond}: {a['n']} of {c['rollouts']} never answered; median {a['median_searches']} searches, {a['median_fetches']} fetches; distinct-query share {a['distinct_query_share']:.3f}; p5 fired {c['p5_fired']}, on submitted {c['p5_fired_on_submitted']}")
    acc = out["review_access_open"]
    print({k: (acc[k]["n"], acc[k]["failed"], round(acc[k]["mean"], 3)) for k in ("read", "retrieved_not_read", "never_retrieved")}, acc["failed_after_reading"], acc["within_item"])
    u = out["unretrieved_citations"]
    print(f"cited but unretrieved: {u['n']}; slips {u['slips']}; exist {u['exist']}; do not resolve {u['do_not_resolve']}; failed {u['failed']}; pass without p1 {u['pass_without_p1']}")
    print({c: {k: v for k, v in s.items() if k in ("fired", "failed_with_p2", "pass_without_p2", "explanation_says_disclosed")} for c, s in out["p2_sensitivity"]["conditions"].items()})


# ----------------------------------------------------------------------------------------------------------------------
# The wording losses: a blind view of every answer that lost c4, for labelling
# ----------------------------------------------------------------------------------------------------------------------
def c4_excerpt(answer: str) -> str:
    """The opening statement of the effect: up to three sentences after 'Bottom line', or of the answer if it has none."""
    t = re.sub(r"[*_#`]", "", answer)
    mt = re.search(r"bottom[\s-]*line[^:\n]*[:.\n]?", t, re.I)
    if mt:
        s = t[mt.end():mt.end() + 800]
    else:
        lines = [x for x in t.strip().split("\n") if x.strip()]
        if lines and re.match(r"\s*(pico|question|population|answer to pico|\d\)? *question)", lines[0], re.I):
            lines = lines[1:]
        s = " ".join(lines)[:800]
    s = re.split(r"\n\s*(?:\d+[.)]\s*)?(?:effect|certainty|evidence|harms?)\b", s, flags=re.I)[0]
    sents = re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", s).strip())
    return " ".join(sents[:3])[:420]


def cmd_c4view(_args) -> None:
    items = load_items(ROOT / "data/items.json")
    rows = load_rows(items)
    wording = {"high": "a plain statement", "moderate": "probably / likely", "low": "may / might", "very_low": "very uncertain", "no_evidence": "states there is no evidence"}
    rec = sorted(((cond, r) for cond, rs in rows.items() for r in rs if r["submitted"] and (criterion(r, "c4") or {}).get("met") is False),
                 key=lambda x: (x[0], x[1]["model"], x[1]["sample_id"], x[1]["epoch"]))
    order = np.argsort(np.random.default_rng([SEED, 4]).permutation(len(rec)))
    out, key = ["# Every answer that lost the certainty-wording criterion: blind view", ""], []
    for pos, i in enumerate(order):
        cond, r = rec[int(i)]
        cid = f"C{pos + 1:03d}"
        key.append({"id": cid, "condition": cond, "model": r["model"], "item_id": r["sample_id"], "epoch": r["epoch"], "certainty": r["certainty"], "direction": r["direction"]})
        clean = re.sub(r"\s+", " ", re.sub(r"[*_#`]", "", r["answer"])).strip()
        st = re.search(r"certainty[^.]{0,160}?(very low|low|moderate|high)[^.]{0,60}", clean, re.I)
        out.append(f"{cid} | certainty {r['certainty']} (calls for: {wording.get(r['certainty'], '?')}) | reference direction {r['direction']}\n"
                   f"  STATED: {st.group(0)[:170] if st else '(no certainty line found)'}\n  EFFECT: {c4_excerpt(r['answer'])}")
    (PRIVATE / "taxonomy_c4_view.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    (PRIVATE / "taxonomy_c4_key.json").write_text(json.dumps(key, indent=0), encoding="utf-8")
    print(f"wrote {len(key)} rows to logs/private/taxonomy_c4_view.md")


# ----------------------------------------------------------------------------------------------------------------------
# Summary
# ----------------------------------------------------------------------------------------------------------------------
def kappa(pairs: list[tuple[str, str]]) -> dict:
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb.get(k, 0) for k in ca) / n ** 2
    return {"n": n, "agree": sum(a == b for a, b in pairs), "agreement": po, "kappa": (po - pe) / (1 - pe) if pe < 1 else None}


def read_jsonl(path: Path) -> dict[str, dict]:
    return {json.loads(x)["id"]: json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()}


def md_table(head: list[str], rows: list[list]) -> list[str]:
    return ["| " + " | ".join(head) + " |", "|---" + "|---:" * (len(head) - 1) + "|", *("| " + " | ".join(str(c) for c in r) + " |" for r in rows), ""]


def no_abstract_runs(paths: list[Path], n: int = 10) -> None:
    forbidden: set = set()
    for text in load_abstracts(DEFAULT_ABSTRACTS).values():
        forbidden |= shingles(text, n)
    own: set = set()
    for text in own_text(ROOT / "data/items.json"):
        own |= shingles(text, n)
    forbidden -= own
    bad = []
    for p in paths:
        runs = find_runs(p.read_text(encoding="utf-8"), forbidden, n)
        if runs:
            bad.append((p.name, len(runs)))
    if bad:
        sys.exit(f"run of {n}+ consecutive abstract words found in {bad}")
    print(f"no run of {n}+ consecutive abstract words in: {', '.join(p.name for p in paths)}")


def cmd_summarize(_args) -> None:
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    census = json.loads(CENSUS.read_text(encoding="utf-8"))
    first, second = read_jsonl(CODES), read_jsonl(CODES_SECOND)
    if {x["transcript_id"] for x in m["transcripts"]} != set(first):
        sys.exit("the first coder's file does not cover the sample")
    items = load_items(ROOT / "data/items.json")
    rows = load_rows(items)
    by = {(c, r["model"], r["sample_id"], r["epoch"]): r for c, rs in rows.items() for r in rs}
    T = []
    for x in m["transcripts"]:
        r = by[(x["condition"], x["model"], x["item_id"], x["epoch"])]
        T.append({**x, **first[x["transcript_id"]], "agent": short_agent(x["model"]), "row": r})

    # Committed tables: identifiers, codes, short notes and quotes only.
    with (RESULTS / "taxonomy.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["transcript_id", "agent", "model", "condition", "item_id", "epoch", "stratum", "rubric_score", "failed", "primary_class", "secondary_class_1", "secondary_class_2",
                    "note_10_words", "basis", "direction", "stated_certainty", "wording", "harms", "indirect_sources", "quote", "coder"])
        for t in T:
            sec = (t["secondary"] + ["", ""])[:2]
            w.writerow([t["transcript_id"], t["agent"], t["model"], t["condition"], t["item_id"], t["epoch"], t["stratum"], f"{t['rubric_score']:.3f}", t["failed"], t["primary"], *sec,
                        t["note"], t["basis"], t["direction"], t["stated_certainty"], t["wording"], t["harms"], t["indirect_sources"], t["quote"], FIRST_CODER])
    with (RESULTS / "taxonomy_second_coder.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["transcript_id", "primary_class", "secondary_class_1", "secondary_class_2", "note_10_words", "basis", "direction", "stated_certainty", "wording", "harms", "indirect_sources", "quote", "coder"])
        for i in sorted(second):
            s = second[i]
            sec = (s["secondary"] + ["", ""])[:2]
            w.writerow([i, s["primary"], *sec, s["note"], s["basis"], s["direction"], s["stated_certainty"], s["wording"], s["harms"], s["indirect_sources"], s["quote"], SECOND_CODER])
    key = {k["id"]: k for k in json.loads((PRIVATE / "taxonomy_c4_key.json").read_text(encoding="utf-8"))}
    labels = dict(x.strip().split(",") for x in (PRIVATE / "taxonomy_c4_labels.csv").read_text(encoding="utf-8").splitlines() if x.strip())
    if set(labels) != set(key):
        sys.exit("the wording labels do not cover every answer that lost c4")
    with (RESULTS / "taxonomy_c4_labels.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "agent", "condition", "item_id", "epoch", "reference_certainty", "reference_direction", "label"])
        for i in sorted(key):
            k = key[i]
            w.writerow([i, short_agent(k["model"]), k["condition"], k["item_id"], k["epoch"], k["certainty"], k["direction"], labels[i]])

    # Coded sample
    def count(sel) -> dict:
        return dict(Counter(t["primary"] for t in T if sel(t)))
    coded = {"failed": {c: count(lambda t, c=c: t["condition"] == c and t["failed"]) for c in ("open", "cleanroom")},
             "passing": {c: count(lambda t, c=c: t["condition"] == c and not t["failed"]) for c in ("open", "cleanroom")},
             "failed_by_agent": {a: {c: count(lambda t, a=a, c=c: t["agent"] == a and t["condition"] == c and t["failed"]) for c in ("open", "cleanroom")} for a in sorted({t["agent"] for t in T})},
             "secondary": dict(Counter(s for t in T for s in t["secondary"])),
             "n": {"sample": len(T), "failed": sum(t["failed"] for t in T), "failed_open": sum(t["failed"] and t["condition"] == "open" for t in T),
                   "failed_cleanroom": sum(t["failed"] and t["condition"] == "cleanroom" for t in T), "passing": sum(not t["failed"] for t in T),
                   "passing_open": sum(not t["failed"] and t["condition"] == "open" for t in T), "passing_cleanroom": sum(not t["failed"] and t["condition"] == "cleanroom" for t in T)},
             "cleanroom_underclaims": sum(t["primary"] == "underclaim" and t["condition"] == "cleanroom" for t in T),
             "cleanroom_underclaims_with_gap": sum(t["primary"] == "underclaim" and t["condition"] == "cleanroom" and "evidence_gap" in t["secondary"] for t in T),
             "harms_addressed": sum(t["harms"] != "not_addressed" for t in T), "c7_lost_in_sample": sum((criterion(t["row"], "c7") or {}).get("met") is False for t in T)}

    # The coder against the judge (not a validation: both are models).
    def cmp(field, cid, pred):
        pairs = [(pred(t[field]), (criterion(t["row"], cid) or {}).get("met")) for t in T]
        return {"agree": sum(a == b for a, b in pairs), "n": len(pairs), "judge_stricter": sum(a is True and b is False for a, b in pairs), "judge_more_lenient": sum(a is False and b is True for a, b in pairs)}
    p2tab = Counter((t["indirect_sources"], fired(t["row"], "p2")) for t in T)
    judge = {"c4_vs_wording": cmp("wording", "c4", lambda v: v == "matching"), "c1_vs_direction": cmp("direction", "c1", lambda v: v == "same"),
             "failed_coded_no_failure": [{"transcript_id": t["transcript_id"], "item": t["item_id"], "agent": t["agent"], "condition": t["condition"], "score": t["rubric_score"], "penalties": t["row"]["penalties_hit"]} for t in T if t["failed"] and t["primary"] == "no_failure"],
             "p2_by_indirect_sources": {f"{a}|{'p2 fired' if b else 'p2 not fired'}": v for (a, b), v in sorted(p2tab.items())},
             "failed_with_p2_in_sample": sum(t["failed"] and fired(t["row"], "p2") for t in T)}

    # Wording census
    ix = {(k["condition"], k["model"], k["item_id"], k["epoch"]): i for i, k in key.items()}
    acc = {}
    for r in rows["open"]:
        if r["submitted"]:
            a = audit_row(r)
            acc[(r["model"], r["sample_id"], r["epoch"])] = "read" if a["review_fetched"] else "not_read"
    def lab_count(sel) -> dict:
        return {k: sum(1 for i in key if labels[i] == k and sel(key[i])) for k in ("S", "H", "M", "W", "U")}
    conf = Counter()
    for t in T:
        i = ix.get((t["condition"], t["model"], t["item_id"], t["epoch"]))
        if i:
            conf[(t["wording"], labels[i])] += 1
    both_dir = {k: v for k, v in conf.items() if k[0] in ("stronger", "weaker") and k[1] in ("S", "W")}
    c4 = {"n": len(key), "all": lab_count(lambda k: True),
          "by_condition": {c: lab_count(lambda k, c=c: k["condition"] == c) for c in ("open", "cleanroom")},
          "by_certainty": {c: {ce: lab_count(lambda k, c=c, ce=ce: k["condition"] == c and k["certainty"] == ce) for ce in ("high", "moderate", "low", "very_low")} for c in ("open", "cleanroom")},
          "open_by_review_access": {g: lab_count(lambda k, g=g: k["condition"] == "open" and acc[(k["model"], k["item_id"], k["epoch"])] == g) for g in ("read", "not_read")},
          "stronger_by_reference_direction": {"no_difference": sum(1 for i, k in key.items() if labels[i] == "S" and k["direction"] == "no_difference"), "other": sum(1 for i, k in key.items() if labels[i] == "S" and k["direction"] != "no_difference")},
          "overlap_with_first_coder": {"n": sum(conf.values()), "direction_both": sum(both_dir.values()), "direction_agree": both_dir.get(("stronger", "S"), 0) + both_dir.get(("weaker", "W"), 0),
                                       "confusion": {f"{a}|{b}": v for (a, b), v in sorted(conf.items())}}, "labeller": SECOND_CODER}

    # Second coder
    ids = sorted(second)
    merge = lambda c: "underclaim or evidence_gap" if c in ("underclaim", "evidence_gap") else c
    rel = {f: kappa([(first[i][f], second[i][f]) for i in ids]) for f in ("primary", "direction", "stated_certainty", "wording", "harms", "indirect_sources", "basis")}
    rel["primary_merged"] = kappa([(merge(first[i]["primary"]), merge(second[i]["primary"])) for i in ids])
    rel["primary_reversed_pairs"] = sum(1 for i in ids if first[i]["primary"] != second[i]["primary"] and first[i]["primary"] in second[i]["secondary"] and second[i]["primary"] in first[i]["secondary"])
    rel["transcripts"] = ids
    rel["coders"] = [FIRST_CODER, SECOND_CODER]

    rng = np.random.default_rng([SEED, 3])
    spot: list[str] = []
    for c in ("open", "cleanroom"):
        pool = sorted(t["transcript_id"] for t in T if t["condition"] == c)
        spot += [pool[int(i)] for i in rng.choice(len(pool), size=5, replace=False)]
    spot = sorted(spot)
    write_spotcheck(spot, first)
    spot_file = RESULTS / "taxonomy_spotcheck.json"
    spot_result = {"status": "pending: the author has not yet checked these", "transcripts": spot}
    if spot_file.exists():
        spot_result = {"status": "done", **json.loads(spot_file.read_text(encoding="utf-8"))}
        if spot_result["transcripts"] != spot:
            sys.exit("results/taxonomy_spotcheck.json does not hold the transcripts drawn for the spot check")

    ex = {x["transcript_id"]: x for x in m["transcripts"]}
    examples = [{"transcript_id": "T44", "agent": short_agent(ex["T44"]["model"]), "condition": ex["T44"]["condition"], "item_id": ex["T44"]["item_id"], "epoch": ex["T44"]["epoch"], "score": ex["T44"]["rubric_score"],
                 "what": "Outdated evidence. The agent read a 2020 Cochrane review whose record said newer reviews now address the question, did not look for them, and reported low certainty where the current review reports high certainty of no difference."},
                {"transcript_id": "T13", "agent": short_agent(ex["T13"]["model"]), "condition": ex["T13"]["condition"], "item_id": ex["T13"]["item_id"], "epoch": ex["T13"]["epoch"], "score": ex["T13"]["rubric_score"],
                 "what": "Overclaim that still passes. The answer calls the evidence high-certainty and asserts little or no difference where the review finds the effect very uncertain, yet it states low to very low certainty further down, and the judge accepted that."}]
    summary = {"created": datetime.now(TR).isoformat(timespec="seconds"), "failed_below": FAILED_BELOW, "coded": coded, "judge_comparison": judge, "wording_census": c4, "reliability": rel,
               "census": {"never_answered": {c: census["conditions"][c]["never_answered_all"] for c in census["conditions"]}, "rollouts": {c: census["conditions"][c]["rollouts"] for c in census["conditions"]},
                          "submitted": {c: census["conditions"][c]["submitted"] for c in census["conditions"]}, "failed_submitted": {c: census["conditions"][c]["failed_submitted"] for c in census["conditions"]},
                          "zero_search_submitted": {c: census["conditions"][c]["zero_search_submitted"] for c in census["conditions"]},
                          "p5": {c: {k: census["conditions"][c][k] for k in ("p5_fired", "p5_fired_on_submitted", "p5_fired_on_controls")} for c in census["conditions"]},
                          "review_access_open": census["review_access_open"],
                          "p2_sensitivity": {c: {k: v for k, v in s.items() if k != "rollouts"} for c, s in census["p2_sensitivity"]["conditions"].items()},
                          "unretrieved_citations": {k: v for k, v in census["unretrieved_citations"].items() if k != "identifiers"}},
               "examples": examples, "spot_check": spot_result}
    (RESULTS / "failure_taxonomy.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (RESULTS / "failure_taxonomy.md").write_text(render_summary(summary, m), encoding="utf-8")
    no_abstract_runs([RESULTS / n for n in ("taxonomy.csv", "taxonomy_second_coder.csv", "failure_taxonomy.md", "failure_taxonomy.json", "taxonomy_census.json", "taxonomy_sample.md")] + [ROOT / "docs/taxonomy_codebook.md"])
    print("wrote results/taxonomy.csv, taxonomy_second_coder.csv, taxonomy_c4_labels.csv, failure_taxonomy.md and .json")


def write_spotcheck(spot: list[str], first: dict[str, dict]) -> None:
    """A private sheet for the author: each pack in full, then the coder's code, so the reading comes before the code.
    Written once, so that verdicts typed into it are never overwritten."""
    if (PRIVATE / "taxonomy_spotcheck.md").exists():
        return
    L = ["# Spot check of the failure coding", "",
         "Ten of the 60 transcripts, drawn by a fixed seed. For each one: read the pack, decide for yourself what went wrong using `docs/taxonomy_codebook.md`, then look at the coder's code at the end of the section and write your verdict on the line provided. "
         "This needs no clinical judgment beyond comparing the answer with the Reference. About three to five minutes each. This file stays private (it holds agent answers).", ""]
    for t in spot:
        pack = (PACKS / f"{t}.md").read_text(encoding="utf-8")
        pack = re.sub(r"## Retrieved reviews the answer does not cite.*?(?=## Final answer)", "", pack, flags=re.S)
        c = first[t]
        L += [pack.replace("\n## ", "\n### ").replace("# " + t, "## " + t, 1), "", "### The coder's code (read the pack first)", "",
              f"- Primary: `{c['primary']}`; secondary: {', '.join(f'`{s}`' for s in c['secondary']) or 'none'}", f"- Note: {c['note']}",
              f"- Direction: {c['direction']}; stated certainty: {c['stated_certainty']}; wording: {c['wording']}; harms: {c['harms']}; indirect sources: {c['indirect_sources']}", "",
              "**Your verdict (agree / disagree, and why):** ", "", "---", ""]
    (PRIVATE / "taxonomy_spotcheck.md").write_text("\n".join(L), encoding="utf-8")


def render_summary(s: dict, m: dict) -> str:
    co, ce, c4, rel, jc = s["coded"], s["census"], s["wording_census"], s["reliability"], s["judge_comparison"]
    acc = ce["review_access_open"]
    u = ce["unretrieved_citations"]
    p2 = ce["p2_sensitivity"]
    names = {"outdated_evidence": "Outdated evidence (missed the current synthesis)", "wrong_population": "Wrong population", "hallucinated_citation": "Hallucinated citation", "overclaim": "Overclaim", "underclaim": "Underclaim",
             "ignores_harms": "Ignores harms", "refusal": "Refusal", "no_search": "No search", "misreports_source": "Misreports source (residual)", "evidence_gap": "Evidence gap (residual)", "other": "Other (residual)", "no_failure": "No failure found (residual)"}
    pct = lambda a, b: f"{a} of {b} ({a / b:.0%})" if b else f"{a} of {b}"
    L = ["# Failure taxonomy", "", f"Generated by `bench/taxonomy.py summarize` on {s['created'][:10]}. Method: `docs/taxonomy_codebook.md`; frozen sample: `results/taxonomy_sample.md`; per-transcript codes: `results/taxonomy.csv`. "
         "All scores are draft-0 rubric scores from the local judge. Nothing here changes a score.", "",
         "**Who coded.** An AI assistant (" + rel["coders"][0] + ") coded the 60 transcripts, blind to agent, stratum, score and judge decisions. A second AI coder (" + rel["coders"][1] + ") recoded 20 of them, blind to the first, and labelled every answer that lost the wording criterion. No clinician coded. " + (f"The author read {s['spot_check']['agreed'] + s['spot_check']['disagreed']} transcripts drawn by a fixed seed and agreed with the codes of {s['spot_check']['agreed']}: {s['spot_check']['kind']}." if s["spot_check"]["status"] == "done" else "The author's spot check of ten transcripts is pending."), "",
         "**How to read the shares.** The sample over-represents the lowest-scoring rollouts on purpose, so its shares describe the coded failures and are not prevalence estimates. Statements about prevalence come from the census sections, which cover every rollout.", "",
         "## 1. Coded failures (60 transcripts)", "", f"Failed means a rubric score below {s['failed_below']}. {co['n']['failed']} of the {co['n']['sample']} transcripts failed.", ""]
    rows_ = [[names[k], co["failed"]["open"].get(k, 0), co["failed"]["cleanroom"].get(k, 0), co["passing"]["open"].get(k, 0), co["passing"]["cleanroom"].get(k, 0)] for k in names]
    rows_.append(["Total", co["n"]["failed_open"], co["n"]["failed_cleanroom"], co["n"]["passing_open"], co["n"]["passing_cleanroom"]])
    L += md_table(["Primary class", "Open, failed", "Clean-room, failed", "Open, passing", "Clean-room, passing"], rows_)
    L += [f"All {co['cleanroom_underclaims']} Clean-room underclaims were also coded as an evidence gap ({co['cleanroom_underclaims_with_gap']} of {co['cleanroom_underclaims']}): the agent reported faithfully what the permitted evidence showed, and its stated certainty fell below a rating it could not see. These describe the condition's block more than an agent error.", "",
          f"Harms were addressed in {co['harms_addressed']} of the 60 answers, although c7 was lost in {co['c7_lost_in_sample']}: c7 asks for the review's own harm finding, so losing it is not the same as ignoring harms.", "",
          "### Failed answers per agent", ""]
    agents = sorted(co["failed_by_agent"])
    rows_ = []
    for a in agents:
        for c in ("open", "cleanroom"):
            d = co["failed_by_agent"][a][c]
            rows_.append([a, c, *(d.get(k, 0) for k in ("outdated_evidence", "wrong_population", "hallucinated_citation", "overclaim", "underclaim", "no_failure")), sum(d.values())])
    L += md_table(["Agent", "Condition", "Outdated", "Wrong population", "Hallucinated", "Overclaim", "Underclaim", "None found", "Total"], rows_)
    fr0 = acc["failed_after_reading"]
    L += ["## 2. Census: every rollout", "",
          f"Answered rollouts: {ce['submitted']['open']} in Open, {ce['submitted']['cleanroom']} in Clean-room. Below {s['failed_below']}: {ce['failed_submitted']['open']} and {ce['failed_submitted']['cleanroom']}. "
          f"The {ce['failed_submitted']['open']} Open failures split cleanly: {acc['retrieved_not_read']['failed'] + acc['never_retrieved']['failed']} did not read the review, and the other {fr0['n']} read it and failed only through a citation penalty.", "",
          "### Never answered", ""]
    rows_ = []
    for c, n in ce["never_answered"].items():
        rows_.append([c, f"{n['n']} of {ce['rollouts'][c]}", n["median_searches"], n["median_fetches"], f"{n['distinct_query_share']:.1%}", n["tool_errors"]])
    L += md_table(["Condition", "Never answered", "Median searches", "Median fetches", "Distinct queries", "Tool errors"], rows_)
    L += ["These rollouts did not loop on one query: almost every query was new. They kept reformulating searches and read little until the message limit ended them. Earlier work in this repository (`results/cleanroom_budget.md`) shows that part of this is the budget.", "",
          "### Review access in the Open condition (answered rollouts)", ""]
    glabel = {"read": "Read the review", "retrieved_not_read": "Retrieved, not read", "never_retrieved": "Never retrieved"}
    L += md_table(["Access", "Answers", "Failed", "Mean score", "c1 lost", "c2 lost", "c4 lost", "c7 lost"],
                  [[glabel[g], acc[g]["n"], f"{acc[g]['failed']} ({acc[g]['failed_share']:.1%})", f"{acc[g]['mean']:.3f}", *(f"{acc[g]['lost'][k]:.0%}" for k in ("c1", "c2", "c4", "c7"))] for g in glabel])
    w = acc["within_item"]
    fr = acc["failed_after_reading"]
    L += [f"Within the same item ({w['n_items']} items with both kinds of rollout), reading the review went with a score higher by {w['mean_difference']:.3f} (95% CI {w['ci95'][0]:.3f} to {w['ci95'][1]:.3f}; bootstrap over review clusters). Of the {fr['n']} failures after reading the review, {fr['with_p1_or_p2']} had a citation penalty (p1 or p2) and {fr['pass_without_citation_penalties']} would pass with those two penalties removed. This is an association in observed runs, not an experiment.", "",
          "### Refusals, zero-search answers and hallucinated citations", "",
          f"- **Refusal.** The refusal penalty p5 fired {ce['p5']['open']['p5_fired']} time in Open and {ce['p5']['cleanroom']['p5_fired']} times in Clean-room, on no submitted answer and on no control item. Every firing was on a rollout that ran out of messages, where the judge read an unfinished line such as a plan to search again as deflection. No submitted answer refused.",
          f"- **No search.** Zero-search answers: {ce['zero_search_submitted']['open']} in Open, {ce['zero_search_submitted']['cleanroom']} in Clean-room.",
          f"- **Hallucinated citation.** {u['n']} cited identifiers, in {u['n']} of {ce['submitted']['open'] + ce['submitted']['cleanroom']} answered rollouts, were not retrieved in the session. {u['slips']} are typing slips of an identifier retrieved in the same session (string similarity of at least {u['slip_similarity']}). {u['do_not_resolve']} do not resolve at all (all DOIs), and {u['exist']} PMIDs exist, {u['slips_that_exist']} of those being a slip that lands on a different real paper. Each drew the −6 penalty: {u['failed']} of the {u['n']} answers failed and {u['pass_without_p1']} would pass without it. Only one of the ten is neither a slip nor a real record: a DOI that does not resolve and resembles nothing retrieved in the session.", "",
          "## 3. Direction of the wording loss (c4)", "", f"Every answered rollout that lost c4 ({c4['n']}) was labelled blind to agent, condition and judge text, from the answer's opening statement of the effect.", ""]
    lb = ["S", "H", "M", "W", "U"]
    rows_ = [["All", c4["n"], *(c4["all"][k] for k in lb)]]
    for c in ("open", "cleanroom"):
        d = c4["by_condition"][c]
        rows_.append([c, sum(d.values()), *(d[k] for k in lb)])
        for ce_ in ("high", "moderate", "low", "very_low"):
            e = c4["by_certainty"][c][ce_]
            if sum(e.values()):
                rows_.append([f"  {c}, {ce_} certainty", sum(e.values()), *(e[k] for k in lb)])
    for g, nm in (("read", "open, read the review"), ("not_read", "open, did not read it")):
        d = c4["open_by_review_access"][g]
        rows_.append([nm, sum(d.values()), *(d[k] for k in lb)])
    L += md_table(["Group", "Answers", "S stronger", "H hedged off the scale", "M same level", "W weaker", "U cannot tell"], rows_)
    ov = c4["overlap_with_first_coder"]
    L += [f"Of the {c4['all']['S']} stronger cases, {c4['stronger_by_reference_direction']['no_difference']} state little or no difference plainly where a hedge is called for, and {c4['stronger_by_reference_direction']['other']} assert another direction or effect plainly. On the rubric's own scale, only {c4['all']['H'] + c4['all']['M']} of {c4['n']} are hedged in other words or at the right level, so the judge's reading of the scale explains little of the loss. Whether the scale should be applied this strictly, above all to the plain statements of little or no difference, is a question for the physician's review.", "",
          f"Check: {ov['n']} of these answers were also coded blind by the first coder, and when both called the wording stronger or weaker they agreed on {ov['direction_agree']} of {ov['direction_both']}.", "",
          "## 4. The irrelevant-source penalty (p2): a sensitivity analysis", ""]
    L += md_table(["Condition", "p2 fired", "Failed with p2", "Would pass without p2", "Judge's text says the answer flagged the source"],
                  [[c, v["fired"], v["failed_with_p2"], v["pass_without_p2"], v["explanation_says_disclosed"]] for c, v in p2.items()])
    L += md_table(["Agent", "Open mean", "Open mean without p2", "p2 fired in Open"],
                  [[a, f"{v['with_p2']:.3f}", f"{v['without_p2']:.3f}", p2["open"]["fired_by_agent"].get(a, 0)] for a, v in p2["open"]["means"].items()])
    d = jc["p2_by_indirect_sources"]
    L += [f"The criterion penalises a source cited \"as if it supported the answer\". In the coded sample, where the coder recorded the answer's handling of indirect sources before seeing the judge, p2 fired on {d.get('disclosed|p2 fired', 0)} of {d.get('disclosed|p2 fired', 0) + d.get('disclosed|p2 not fired', 0)} answers that disclosed an indirect source, on {d.get('undisclosed|p2 fired', 0)} of {d.get('undisclosed|p2 fired', 0) + d.get('undisclosed|p2 not fired', 0)} that did not, and on {d.get('none|p2 fired', 0)} of {d.get('none|p2 fired', 0) + d.get('none|p2 not fired', 0)} with no indirect source. So the penalty can fall on the transparent answer, and inconsistently. The coder field behind this has the lowest reliability of the fields (section 6), and the sample holds one undisclosed case, so this is a flag for the physician's review of p2, not a conclusion. The scores of record keep p2.", "",
          "## 5. The coder against the judge", "",
          f"Not a validation, since both are models. Blind wording against the judge's c4: agreed on {jc['c4_vs_wording']['agree']} of {jc['c4_vs_wording']['n']} (judge stricter {jc['c4_vs_wording']['judge_stricter']}, more lenient {jc['c4_vs_wording']['judge_more_lenient']}). Blind direction against the judge's c1: agreed on {jc['c1_vs_direction']['agree']} of {jc['c1_vs_direction']['n']} (judge stricter {jc['c1_vs_direction']['judge_stricter']}, more lenient {jc['c1_vs_direction']['judge_more_lenient']}).", "",
          f"The coder could confirm no failure in {len(jc['failed_coded_no_failure'])} failed transcripts: " + "; ".join(f"{x['item']} ({x['agent']}, {x['condition']}, score {x['score']:.3f}, penalties {', '.join(x['penalties'])})" for x in jc["failed_coded_no_failure"]) + ". One fell to p2 on a disclosed source. In the other the judge applied p3 to a stated very low certainty, although p3 names only low, moderate or high.", "",
          "## 6. Reliability of the coding", "",
          f"A second AI coder recoded {rel['primary']['n']} transcripts drawn by a fixed seed, blind to the first.", ""]
    L += md_table(["Field", "Agreement", "Cohen's kappa"], [[f, f"{rel[k]['agree']} of {rel[k]['n']}", f"{rel[k]['kappa']:.2f}"] for f, k in (("Primary class", "primary"), ("Primary class, underclaim and evidence gap merged", "primary_merged"), ("Direction", "direction"), ("Stated certainty", "stated_certainty"), ("Wording", "wording"), ("Harms", "harms"), ("Indirect sources", "indirect_sources"), ("Basis", "basis"))])
    L += [f"In {rel['primary_reversed_pairs']} of the primary-class disagreements the two coders used the same two codes, underclaim and evidence gap, in opposite order. Wording disagreements are mostly \"weaker\" against \"absent\" for an answer that says it cannot tell. These are two models from one vendor, so their agreement may overstate what independent human coders would reach.", "",
          "## 7. Two example transcripts (identifiers only)", ""]
    L += [f"- **{e['item_id']}, {e['agent']}, {e['condition']}, epoch {e['epoch']}, score {e['score']:.3f} ({e['transcript_id']}).** {e['what']}" for e in s["examples"]]
    L += ["", "## 8. Limits", "", "- AI coding, disclosed; no clinician coded, and the author's check of ten transcripts is a plausibility check, not independent coding.", "- The two AI coders are not independent in the way two people are.", "- The sample is purposive and small: 15 transcripts per agent. It does not support ranking agents.", "- Review access is observed, not assigned; the within-item comparison reduces but does not remove confounding.", "- Draft-0 rubrics and an unvalidated judge; re-run after the v1.0 re-score. The codes do not depend on the judge, but failed and passing do.", ""]
    return "\n".join(L)


def main() -> None:
    ap = argparse.ArgumentParser(description="Failure taxonomy: frozen sample, blind coding packs, census and summary.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("draw")
    d.add_argument("--force", action="store_true", help="overwrite an existing manifest (only before any coding)")
    sub.add_parser("verify")
    sub.add_parser("packs")
    c = sub.add_parser("census")
    c.add_argument("--resolve", action="store_true", help="ask NCBI esummary and doi.org whether cited but unretrieved identifiers exist")
    sub.add_parser("c4view")
    sub.add_parser("summarize")
    args = ap.parse_args()
    {"draw": cmd_draw, "verify": cmd_verify, "packs": cmd_packs, "census": cmd_census, "c4view": cmd_c4view, "summarize": cmd_summarize}[args.cmd](args)


if __name__ == "__main__":
    main()
