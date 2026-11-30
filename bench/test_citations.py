"""Unit checks for the citation parser (run: python bench/test_citations.py). Strings come from real transcripts."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.tools import cited_identifiers, clean_doi  # noqa: E402

CASES = {
    # Stage A matrix, 25 Oct 2026: markdown emphasis and brackets glued to DOIs
    "10.1002/14651858.CD010051.pub3**": "10.1002/14651858.CD010051.pub3",
    "10.1038/s41591-024-03132-1).**": "10.1038/s41591-024-03132-1",
    "10.1002/14651858.CD004152.pub5)**": "10.1002/14651858.CD004152.pub5",
    "10.1002/14651858.CD012023.pub2**": "10.1002/14651858.CD012023.pub2",
    # pilot, 23 Oct 2026: Elsevier parentheses stay; trailing punctuation goes
    "10.1016/S0140-6736(16)30272-0": "10.1016/S0140-6736(16)30272-0",
    "10.1016/S0140-6736(16)30272-0).": "10.1016/S0140-6736(16)30272-0",
    "10.1002/14651858.CD001800.pub5,": "10.1002/14651858.CD001800.pub5",
    # genuine transcription errors are kept as cited (they are the agent's error, not the parser's)
    "10.1002/14651858.CD013291.p2": "10.1002/14651858.CD013291.p2",
    "10.3945/ajcr.2009.28145": "10.3945/ajcr.2009.28145",
}
for raw, want in CASES.items():
    got = clean_doi(raw)
    assert got == want, f"clean_doi({raw!r}) = {got!r}, want {want!r}"

TEXT = ("Sources: **DOI 10.1002/14651858.CD010051.pub3** and PMID 42464966; see also (doi:10.1038/s41591-024-03132-1).** "
        "JAMA Network Open 2024;7(8):e2426225 is not a PMID; NCT01234567 neither; 10.1016/S0140-6736(16)30272-0 keeps its brackets.")
ids = set(cited_identifiers(TEXT))
assert "DOI:10.1002/14651858.CD010051.pub3" in ids, ids
assert "DOI:10.1038/s41591-024-03132-1" in ids, ids
assert "DOI:10.1016/S0140-6736(16)30272-0" in ids, ids
assert "PMID:42464966" in ids, ids
assert not any(x.endswith("*") or x.endswith(")") for x in ids), ids
assert "PMID:2426225" not in ids and "PMID:01234567" not in ids, ids
print(f"citation parser: {len(CASES)} clean_doi cases and the prose check pass; identifiers found: {sorted(ids)}")
