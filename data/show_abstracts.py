"""Print compact screening extracts (objectives, outcomes, results, conclusions) for given PMIDs from the local cache.

Usage: python data/show_abstracts.py PMID [PMID ...] [--full]
Reads data/raw/pubmed_*.xml written by 01_list_reviews.py. Output contains abstract text: for screening only, never commit it.
"""
import glob
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("lr", HERE / "01_list_reviews.py")
lr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lr)

full = "--full" in sys.argv
pmids = [a for a in sys.argv[1:] if a.isdigit()]
recs = {}
for f in sorted(glob.glob(str(HERE / "raw" / "pubmed_*.xml"))):
    recs |= lr.parse_articles(Path(f).read_text())
for p in pmids:
    r = recs.get(p)
    if not r:
        print(f"{p}: not in cache\n")
        continue
    sec = dict((lab.upper(), txt) for lab, txt in r["sections"])
    cap = (lambda s, n: s if full or len(s) <= n else s[:n] + " […]")
    print(f"=== {p} | {r['title']} | {r['journal_date']} | DOI {r['doi']}")
    for keys, n in [(("OBJECTIVES",), 400), (("OUTCOMES", "SELECTION CRITERIA", "ELIGIBILITY CRITERIA"), 500),
                    (("SYNTHESIS OF RESULTS", "MAIN RESULTS", "RESULTS"), 2600), (("AUTHORS' CONCLUSIONS", "CONCLUSIONS"), 600)]:
        txt = next((sec[k] for k in keys if k in sec), "")
        if txt:
            print(f"[{next(k for k in keys if k in sec)}] {cap(re.sub(chr(10), ' ', txt), n)}")
    print()
