"""Redact Inspect logs for publication and verify that no Cochrane abstract text survives (Part 3.10 release checklist).

Usage (repo root):
  python bench/redact_logs.py --src logs/pilot --dst logs_public/pilot
Options: --abstracts <glob> (repeatable; default: data/raw/pubmed_tier*.xml, pubmed_previous_*.xml and
pubmed_predecessors_manual.xml), --min-run 10, --min-alpha 0, --items data/items.json, --mask-overlaps, --forbid <string>
(repeatable).

What is kept: the system prompt, the agent's messages and tool calls, the submitted answer, the judge's decisions and
explanations, the RETRIEVED_IDS line of every tool result and, per record, the PMID, date, journal, DOI, publication
types and title. What is removed: every abstract (the ABSTRACT: block of pubmed_fetch and europepmc_search results),
wherever the tool result is stored in the log (messages, tool events, model events including the raw API request, state
changes). Absolute paths of this machine are replaced by <repo> and ~. Raw logs under logs/ are never published.

Verification (the script exits with status 1 when it fails): the written .eval files are opened again and every string
in every member of the archive is scanned for a run of --min-run (default 10) consecutive words that also occurs in a
cached Cochrane abstract (words = [a-z0-9]+ as in data/validate_items.py; runs that already occur in the public item
fields of data/items.json, such as the question or a rubric criterion quoting the review's estimate, are the author's
own artefacts and do not count); and no file may contain any value of .env (the NCBI key and e-mail among them; read for
the comparison only, never printed), the repository path or the home directory.

--min-alpha N counts a window only when at least N of its words are alphabetic. The default 0 is the literal rule and
also flags effect-estimate strings ("1.81, 95% CI 1.33 to 2.47; 5 studies, 1611 participants" is 12 tokens), which
are facts already published in items.json; --min-alpha 7 restricts the check and the masking to prose.

--mask-overlaps replaces every surviving run (in the agent's own text or the judge's quotes of it) with
"[N words omitted: overlap with a review abstract]" before writing, and the verification then runs on the masked log.
It is off by default because the agent's messages are meant to be kept verbatim; use it when the verification fails.
"""
from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dotenv import dotenv_values
from inspect_ai.log import EvalLog, read_eval_log, write_eval_log

from bench.tools import ID_LINE

ROOT = Path(__file__).resolve().parents[1]
WORD = re.compile(r"[a-z0-9]+")
DEFAULT_ABSTRACTS = ["data/raw/pubmed_tier*.xml", "data/raw/pubmed_previous_*.xml", "data/raw/pubmed_predecessors_manual.xml"]
RECORD_HEADER = re.compile(r"^(?:\d+\. )?PMID \S+ \| ")        # pubmed_fetch: "PMID x | date | journal | DOI y | types"; searches: "k. PMID x | ..."
ABSTRACT_TAG = "ABSTRACT:"
REMOVED_NOTE = "ABSTRACT: [removed in the public log; the abstract is fetched at run time from PubMed or Europe PMC]"


# ----------------------------------------------------------------------------------------------------------------------
# Reduction of tool results
# ----------------------------------------------------------------------------------------------------------------------
def reduce_tool_output(text: str) -> tuple[str, int]:
    """Drop the ABSTRACT blocks of a literature tool result; returns (reduced text, characters removed).

    Record headers, titles, NOTE lines, the identifier line and the summary line stay. An abstract block runs from a
    line starting with ABSTRACT: to the next record header, NOTE line, identifier line or end of text (blank lines inside
    an abstract do not end it)."""
    if ID_LINE not in text or ABSTRACT_TAG not in text:
        return text, 0
    out: list[str] = []
    removed = 0
    in_abstract = False
    for line in text.split("\n"):
        stripped = line.lstrip()
        if stripped.startswith(ABSTRACT_TAG):
            in_abstract = True
            removed += len(stripped) - len(ABSTRACT_TAG)
            out.append(line[: len(line) - len(stripped)] + REMOVED_NOTE)
            continue
        if in_abstract:
            if RECORD_HEADER.match(line) or stripped.startswith("NOTE:") or line.startswith(ID_LINE) or stripped.startswith("<END_TOOL_OUTPUT>"):
                in_abstract = False
                if RECORD_HEADER.match(line) and out and out[-1] != "":
                    out.append("")
                out.append(line)
            else:
                removed += len(line)
            continue
        out.append(line)
    return "\n".join(out), removed


def walk(obj, fn):
    """Apply fn to every string leaf of a JSON-like tree (dict values, list items)."""
    if isinstance(obj, str):
        return fn(obj)
    if isinstance(obj, list):
        return [walk(v, fn) for v in obj]
    if isinstance(obj, dict):
        return {k: walk(v, fn) for k, v in obj.items()}
    return obj


def walk_paths(obj, path="$"):
    """Yield (json path, string) for every string leaf."""
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_paths(v, f"{path}[{i}]")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk_paths(v, f"{path}.{k}")


# ----------------------------------------------------------------------------------------------------------------------
# Abstract shingles
# ----------------------------------------------------------------------------------------------------------------------
def _list_reviews_module():
    spec = importlib.util.spec_from_file_location("list_reviews", ROOT / "data" / "01_list_reviews.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_abstracts(patterns: list[str]) -> dict[str, str]:
    """PMID to abstract text for every cached PubMed record (files with several concatenated documents are chunked)."""
    lr = _list_reviews_module()
    out: dict[str, str] = {}
    for pattern in patterns:
        for path in sorted(glob.glob(str(ROOT / pattern) if not Path(pattern).is_absolute() else pattern)):
            xml_text = Path(path).read_text(encoding="utf-8")
            try:
                recs = lr.parse_articles(xml_text)
            except ET.ParseError:
                recs = {}
                for chunk in re.findall(r"<PubmedArticle>.*?</PubmedArticle>", xml_text, re.S):
                    recs |= lr.parse_articles("<PubmedArticleSet>" + chunk + "</PubmedArticleSet>")
            out |= {p: r["abstract"] for p, r in recs.items() if r.get("abstract")}
    return out


def words(text: str) -> list[str]:
    return WORD.findall(text.lower())


def shingles(text: str, n: int) -> set[tuple[str, ...]]:
    w = words(text)
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def own_text(items_path: Path) -> list[str]:
    """Every string of the public items file (questions, structured facts, notes, rubric criteria): these are the author's
    own artefacts, released in data/items.json, so runs found there are not leaks."""
    items = json.loads(items_path.read_text(encoding="utf-8"))
    return [s for _, s in walk_paths(items) if isinstance(s, str)]


def find_runs(text: str, forbidden: set[tuple[str, ...]], n: int, min_alpha: int = 0) -> list[tuple[int, int, int]]:
    """(char start, char end, word count) of every maximal run of words whose n-word windows all occur in forbidden.

    A window counts only if at least min_alpha of its n tokens are alphabetic (letters only); with the default 0 every
    window counts, including effect-estimate strings such as "1.81, 95% CI 1.33 to 2.47; 5 studies, 1611 participants"
    whose tokens are mostly numbers."""
    toks = [(m.start(), m.end(), m.group()) for m in WORD.finditer(text.lower())]
    if len(toks) < n:
        return []
    hit = [False] * len(toks)
    for i in range(len(toks) - n + 1):
        window = toks[i:i + n]
        if min_alpha and sum(1 for t in window if t[2].isalpha()) < min_alpha:
            continue
        if tuple(t[2] for t in window) in forbidden:
            for j in range(i, i + n):
                hit[j] = True
    runs, i = [], 0
    while i < len(toks):
        if hit[i]:
            j = i
            while j + 1 < len(toks) and hit[j + 1]:
                j += 1
            runs.append((toks[i][0], toks[j][1], j - i + 1))
            i = j + 1
        else:
            i += 1
    return runs


def mask_runs(text: str, runs: list[tuple[int, int, int]]) -> str:
    for start, end, k in sorted(runs, reverse=True):
        text = text[:start] + f"[{k} words omitted: overlap with a review abstract]" + text[end:]
    return text


# ----------------------------------------------------------------------------------------------------------------------
# Redaction of one log
# ----------------------------------------------------------------------------------------------------------------------
def redact_log(log: EvalLog, replacements: list[tuple[str, str]], forbidden: set | None, n: int, mask: bool,
               min_alpha: int = 0) -> tuple[EvalLog, dict]:
    stats = {"tool_strings_reduced": 0, "tool_messages_reduced": 0, "chars_removed": 0, "runs_masked": 0, "paths_replaced": 0}

    def scrub(s: str) -> str:
        if ID_LINE in s:
            s2, removed = reduce_tool_output(s)
            if removed:
                stats["tool_strings_reduced"] += 1
                stats["chars_removed"] += removed
                s = s2
        for old, new in replacements:
            if old and old in s:
                stats["paths_replaced"] += s.count(old)
                s = s.replace(old, new)
        if mask and forbidden:
            runs = find_runs(s, forbidden, n, min_alpha)
            if runs:
                stats["runs_masked"] += len(runs)
                s = mask_runs(s, runs)
        return s

    # count the tool messages of the transcript that carry an abstract (the per-message figure of the report)
    for sample in log.samples or []:
        for m in sample.messages:
            if m.role == "tool" and ID_LINE in (m.text or "") and ABSTRACT_TAG in (m.text or ""):
                stats["tool_messages_reduced"] += 1
    data = log.model_dump(mode="json", exclude_none=False)
    data = walk(data, scrub)
    new = EvalLog.model_validate(data)
    return new, stats


# ----------------------------------------------------------------------------------------------------------------------
# Verification of the written file
# ----------------------------------------------------------------------------------------------------------------------
def verify_file(path: Path, forbidden: set, n: int, secrets: list[tuple[str, str]], min_alpha: int = 0) -> dict:
    """Scan every string of every member of the .eval archive. Returns counts and the locations of hits."""
    report = {"file": path.name, "members": 0, "strings": 0, "run_hits": [], "secret_hits": []}
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            report["members"] += 1
            raw = z.read(name).decode("utf-8", "replace")
            try:
                tree = json.loads(raw)
                leaves = list(walk_paths(tree))
            except json.JSONDecodeError:
                leaves = [("raw", raw)]
            for p, s in leaves:
                report["strings"] += 1
                for start, end, k in find_runs(s, forbidden, n, min_alpha):
                    report["run_hits"].append({"member": name, "path": p, "words": k, "starts_with": " ".join(words(s[start:end])[:3]) + " ..."})
                for label, value in secrets:
                    if value and value in s:
                        report["secret_hits"].append({"member": name, "path": p, "what": label})
            for label, value in secrets:                     # raw text too, in case a value is split by JSON escaping
                if value and value in raw and not any(h["member"] == name and h["what"] == label for h in report["secret_hits"]):
                    report["secret_hits"].append({"member": name, "path": "raw", "what": label})
    return report


def env_secrets() -> list[tuple[str, str]]:
    """(label, value) for every non-empty value in .env; values are compared, never printed."""
    env = dotenv_values(ROOT / ".env") if (ROOT / ".env").exists() else {}
    return [(k, str(v).strip()) for k, v in env.items() if v and len(str(v).strip()) >= 6]


def main() -> None:
    ap = argparse.ArgumentParser(description="Redact EvidenceAgentBench logs for publication and verify the result.")
    ap.add_argument("--src", required=True, help="directory with raw .eval logs (or one file)")
    ap.add_argument("--dst", required=True, help="directory for the redacted logs (e.g. logs_public/<run>)")
    ap.add_argument("--abstracts", action="append", default=None, help="glob of cached PubMed XML (repeatable)")
    ap.add_argument("--items", default="data/items.json")
    ap.add_argument("--min-run", type=int, default=10)
    ap.add_argument("--min-alpha", type=int, default=0,
                    help="a window counts only if at least this many of its words are alphabetic (0: every window counts; 7 ignores effect-estimate strings made of numbers)")
    ap.add_argument("--mask-overlaps", action="store_true", help="mask surviving abstract runs in agent text before writing")
    ap.add_argument("--forbid", action="append", default=[], help="extra strings that must not appear in the redacted logs")
    args = ap.parse_args()

    src, dst = Path(args.src), Path(args.dst)
    files = sorted(src.glob("*.eval")) if src.is_dir() else [src]
    if not files:
        sys.exit(f"no .eval logs in {src}")
    dst.mkdir(parents=True, exist_ok=True)

    abstracts = load_abstracts(args.abstracts or DEFAULT_ABSTRACTS)
    abstract_shingles: set = set()
    for text in abstracts.values():
        abstract_shingles |= shingles(text, args.min_run)
    own: set = set()
    for text in own_text(Path(args.items) if Path(args.items).is_absolute() else ROOT / args.items):
        own |= shingles(text, args.min_run)
    forbidden = abstract_shingles - own
    print(f"abstracts: {len(abstracts)} records, {len(abstract_shingles)} distinct {args.min_run}-word runs; "
          f"{len(abstract_shingles & own)} also occur in the public item fields and are allowed; {len(forbidden)} forbidden"
          + (f"; windows with fewer than {args.min_alpha} alphabetic words are not counted" if args.min_alpha else ""))

    home = str(Path.home())
    replacements = [(str(ROOT), "<repo>"), (home, "~")]
    secrets = env_secrets() + [("repo path", str(ROOT)), ("home directory", home)] + [(f"forbidden string {i + 1}", s) for i, s in enumerate(args.forbid)]
    print(f"forbidden strings checked: {len(secrets)} ({len(env_secrets())} values from .env, the repository path, the home directory"
          + (f", {len(args.forbid)} given with --forbid)" if args.forbid else ")"))

    ok = True
    totals = {"tool_strings_reduced": 0, "tool_messages_reduced": 0, "chars_removed": 0, "runs_masked": 0, "run_hits": 0, "secret_hits": 0}
    for f in files:
        log = read_eval_log(str(f), resolve_attachments="full")
        new, stats = redact_log(log, replacements, forbidden, args.min_run, args.mask_overlaps, args.min_alpha)
        out = dst / f.name
        write_eval_log(new, str(out))
        back = read_eval_log(str(out))
        n_scores = sum(1 for s in (back.samples or []) if s.scores)
        rep = verify_file(out, forbidden, args.min_run, secrets, args.min_alpha)
        for k in ("tool_strings_reduced", "tool_messages_reduced", "chars_removed", "runs_masked"):
            totals[k] += stats[k]
        totals["run_hits"] += len(rep["run_hits"])
        totals["secret_hits"] += len(rep["secret_hits"])
        print(f"{f.name}: {len(back.samples or [])} samples ({n_scores} scored) -> {out}; "
              f"{stats['tool_messages_reduced']} tool messages and {stats['tool_strings_reduced']} stored copies reduced, "
              f"{stats['chars_removed']:,} abstract characters removed, {stats['paths_replaced']} path strings replaced"
              + (f", {stats['runs_masked']} overlapping runs masked" if args.mask_overlaps else ""))
        print(f"   verification: {rep['members']} archive members, {rep['strings']} strings scanned, "
              f"{len(rep['run_hits'])} abstract runs of {args.min_run}+ words, {len(rep['secret_hits'])} forbidden strings")
        for h in rep["run_hits"][:20]:
            print(f"     RUN  {h['member']} {h['path']}: {h['words']} words, starts with '{h['starts_with']}'")
        if len(rep["run_hits"]) > 20:
            print(f"     ... {len(rep['run_hits']) - 20} more")
        for h in rep["secret_hits"]:
            print(f"     SECRET {h['member']} {h['path']}: {h['what']}")
        if rep["run_hits"] or rep["secret_hits"]:
            ok = False
    print(f"\ntotal: {len(files)} logs, {totals['tool_messages_reduced']} tool messages reduced ({totals['tool_strings_reduced']} stored copies incl. events), "
          f"{totals['chars_removed']:,} abstract characters removed" + (f", {totals['runs_masked']} runs masked" if args.mask_overlaps else ""))
    if ok:
        print(f"VERIFICATION PASSED: no run of {args.min_run}+ consecutive abstract words and no forbidden string in {dst}")
    else:
        print(f"VERIFICATION FAILED: {totals['run_hits']} abstract runs, {totals['secret_hits']} forbidden strings; do not publish {dst}"
              + ("" if args.mask_overlaps else " (re-run with --mask-overlaps to mask the runs in the agent's text)"))
        sys.exit(1)


if __name__ == "__main__":
    main()
