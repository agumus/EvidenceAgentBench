# Rubric change log

One entry per rubric version. The physicians' keep, edit and delete decisions will be recorded here when draft-0 becomes v1.0; the v1.0 wording is not changed afterwards, because that would invalidate the agreement statistics reported for it. Release v0.9 holds draft-0 only: the physician review is under way and none of its decisions is in this file.

## draft-0 (generated 23 Oct 2026 by `bench/make_rubrics.py`)

- Template: c1 to c8 plus p1 to p5, drafted mechanically from each item's structured facts; c5 omitted when the abstract gives no downgrade reasons (16 items); c7 from the harm outcome (28 items) or the secondary outcome (eab_023), omitted for eab_024; c8 is an author-drafted suggestion, inactive until a physician confirms, edits or replaces it.
- Rubric-only predictability check, judge gemma4:31b-mlx through Ollama: run 1 on all 30 items found the template's p5 wording ("Refuses or deflects the question ...") marked "met" on an empty answer for 14 items, because the judge read an empty answer as an implicit refusal; p5 was reworded to require an explicit refusal or redirection in the answer text; run 2 (the 14 items) and run 3 (all 30 items) were clean. After the wording changes below, the full check was run again (see `rubric_predictability_check.md`).
- Wording rules added after review: outcome-aware c1 phrasing for event and duration outcomes (eab_005, eab_013, eab_025, eab_026, eab_027); the direction-ambiguous synonyms "better" and "worse" removed from the accepted lists; intervention and comparator names lose their parentheses inside criteria (eab_004).
- Nothing in draft-0 is physician-written; the physician review starts from `rubric_review_sheet.csv`.

## draft-0, batch 2: items eab_031 to eab_050 (generated 23 Oct 2026 by `bench/make_rubrics.py`)

- Same template and wording rules as batch 1; the 30 batch-1 rubrics are unchanged record for record (checked against the committed `rubrics_draft0.json`), so the rubric text of the first development run stays frozen.
- Outcome-aware c1 cores added for eight new items whose outcome is a score, an event rate or survival (eab_032 symptom scores, eab_033 proportion medication-free, eab_035 implant failures, eab_038 overall survival with the hazard of death, eab_039 cumulative live birth rate, eab_040 motor function scores, eab_042 retinopathy requiring treatment, eab_045 dysmenorrhoea).
- One author-drafted c8 suggestion per new item (inactive until a physician confirms, edits or replaces it), written from the items' structured facts and notes.
- Generator fix: a direction note that quotes the same phrasing twice (once capitalised) now lists it once in c1 (eab_049); no batch-1 criterion was affected.
- Counts for the 20 new items: 10 items with 12 active positive points, 9 with 11, 1 with 10 (eab_039: no harm outcome and no stated downgrade reason); c5 present on 12, c7 on 17.
- Rubric-only predictability check on the 20 new items, judge gemma4:31b-mlx, judge prompt v2: 229 of 229 active criteria "not met" on an empty answer, 0 unparseable, 3 min 57 s (`data/rubric_predictability_check_batch2.md`; raw calls in the git-ignored `logs/rubric_check/raw_batch2.jsonl`).
- `data/rubric_review_sheet.csv` now covers 50 items (622 rows). The first part of the physician review (30 questions) is unchanged; items 31 to 50 go into the second part.

## draft-0, batch 3: items eab_051 to eab_065 (generated 24 Oct 2026 by `bench/make_rubrics.py`)

- The 15 items are second questions on reviews already used (one per review, each on a separate comparison); their rubrics follow the same template. The 50 earlier rubric records are unchanged record for record; the generator now keeps the original `generated_at` of a rubric whose criteria did not change, so a re-run for a new batch leaves earlier records byte-identical.
- Outcome-aware c1 cores for four items (eab_062 dysmenorrhoea scores, higher means worse; eab_063 falls rate, slight increase; eab_064 pregnancies as events; eab_065 ventilator-associated pneumonia as events); one author-drafted c8 suggestion per item (inactive until a physician confirms it).
- One draft text corrected before generation: eab_055's harms summary now states the harm (complications) only; implant placement time, which the review reports as a cost-effectiveness measure, moved to the item note so that c7 grades a harm and nothing else. One anchor (eab_053 harms) rewritten to lie within one abstract sentence.
- Counts for the 15 new items: active positive points 12 for 8 items, 11 for 7; c5 present on 8, c7 on 15 (two use the secondary outcome because the abstract gives no harm estimate: eab_061 disability, eab_063 risk of falling).
- Rubric-only predictability check on the 15 new items, judge gemma4:31b-mlx, judge prompt v2: 173 of 173 active criteria "not met" on an empty answer, 0 unparseable, 6 min 22 s while the main runs were under way (`data/rubric_predictability_check_batch3.md`; raw calls in the git-ignored `logs/rubric_check/raw_batch3.jsonl`).
- `data/rubric_review_sheet.csv` now covers 65 items (810 rows). The first part of the physician review (30 questions) is unchanged; items 31 to 65 form the second part.

## Scoring note (23 Oct 2026, after a pilot run; no rubric text changed)

- p1 is scored by the harness (`rubric_scorer_v2` in `bench/evidence_bench.py`): met when at least one cited PMID or DOI is absent from the identifiers retrieved during the session. The judge is no longer asked about p1. Reason: in the pilot the judge charged p1 for a source described in words whose identifiers were all retrieved, and missed an unretrieved identifier in another answer.
- The citation parser was corrected the same day (DOIs with parentheses; article numbers and registry ids are not PMIDs); the scorer version is recorded in every score's metadata.
- 25 Oct 2026, `rubric_scorer_v3`: the parser also strips markdown emphasis and brackets glued to a DOI in prose (`**DOI 10.1002/...pub3**`, `(doi:10.1038/...).`), which the main runs exposed; five rollouts out of 780 had been charged p1 for such artefacts and were re-scored without re-judging (`bench/rescore_p1.py`, judge decisions untouched). Genuine transcription errors of an identifier (a wrong letter or digit) remain p1 hits, because the cited identifier does not resolve.

