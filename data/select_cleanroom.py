"""T2.11b step 3: choose the items that run in the Clean-room condition and write data/cleanroom_selection.json.

Rule (Part 3.3 / 02b T2.11b): about 40 items that have at least three review-cited PMIDs, stratified by the GRADE certainty
of the primary outcome (proportional allocation, largest remainders), drawn with numpy's default_rng(seed). build_items.py reads
the selection file and sets `cleanroom: true` on exactly these ids, so the flags survive every rebuild. Re-running this script
with the same items and seed reproduces the same selection; the file records the rule, the seed, the eligible counts and the ids.

Usage: python data/select_cleanroom.py [--n 40] [--seed 7] [--min-cited 3]
"""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parent
ORDER = ["high", "moderate", "low", "very_low", "no_evidence"]


def allocate(counts: dict[str, int], n: int) -> dict[str, int]:
    """Proportional allocation of n draws over strata with the largest-remainder rule (never more than the stratum holds)."""
    total = sum(counts.values())
    raw = {k: n * v / total for k, v in counts.items()}
    alloc = {k: min(int(raw[k]), counts[k]) for k in counts}
    rest = n - sum(alloc.values())
    for k in sorted(counts, key=lambda k: (-(raw[k] - int(raw[k])), ORDER.index(k) if k in ORDER else 99)):
        if rest <= 0:
            break
        if alloc[k] < counts[k]:
            alloc[k] += 1
            rest -= 1
    return alloc


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--min-cited", type=int, default=3)
    args = ap.parse_args()
    items = json.loads((DATA / "items.json").read_text(encoding="utf-8"))
    eligible = [it for it in items if len(it.get("review_cited_pmids") or []) >= args.min_cited]
    by_cert: dict[str, list[str]] = defaultdict(list)
    for it in eligible:
        by_cert[it["reference"]["certainty"]].append(it["id"])
    counts = {k: len(v) for k, v in by_cert.items()}
    alloc = allocate(counts, min(args.n, len(eligible)))
    rng = np.random.default_rng(args.seed)
    picked: list[str] = []
    for k in sorted(by_cert, key=lambda k: ORDER.index(k) if k in ORDER else 99):
        ids = sorted(by_cert[k])
        picked += sorted(rng.choice(ids, size=alloc[k], replace=False).tolist())
    out = {
        "rule": f"items with at least {args.min_cited} review-cited PMIDs, stratified by primary-outcome certainty, proportional allocation "
                f"with largest remainders, numpy default_rng(seed) choice without replacement within each stratum",
        "seed": args.seed, "n_requested": args.n, "n_items": len(items), "n_eligible": len(eligible),
        "eligible_by_certainty": {k: counts[k] for k in sorted(counts, key=lambda k: ORDER.index(k) if k in ORDER else 99)},
        "allocation": {k: alloc[k] for k in sorted(alloc, key=lambda k: ORDER.index(k) if k in ORDER else 99)},
        "items": sorted(picked),
    }
    (DATA / "cleanroom_selection.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    clusters = Counter(next(it["review"]["pmid"] for it in items if it["id"] == i) for i in picked)
    print(f"cleanroom selection: {len(picked)} of {len(eligible)} eligible items ({len(items)} total); allocation {out['allocation']}; "
          f"reviews with both items flagged: {sum(1 for v in clusters.values() if v > 1)}; written data/cleanroom_selection.json")


if __name__ == "__main__":
    main()
