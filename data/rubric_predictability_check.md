# Rubric-only predictability check (Part 3.4.4)

Run started 2026-10-23T03:37:44; judge `gemma4:31b-mlx` through Ollama's local API (thinking off, JSON output format, temperature 0, num_ctx 16384, output cap 300 tokens); judge prompt: grader_template_v2 (2026-10-23; Part 3.5.2 template plus current-year and list-only sentences) with an empty answer and no retrieved identifiers; items run sequentially.

Rule: every positive criterion must come back "not met" and every penalty "not met" on an empty answer.

- Items: 30
- Active criteria judged: 343
- Judge calls (including retries): 343
- Wall time: 6 min 12 s (1.1 s per call)
- Criteria marked "met": 0
- Criteria unparseable after 3 attempts: 0
- Result: **PASS**

## Failures

None: every criterion came back "not met" on the empty answer.

## Per-item totals

| Item | Criteria judged | Met | Unparseable |
|---|---|---|---|
| eab_001 | 11 | 0 | 0 |
| eab_002 | 11 | 0 | 0 |
| eab_003 | 12 | 0 | 0 |
| eab_004 | 11 | 0 | 0 |
| eab_005 | 12 | 0 | 0 |
| eab_006 | 12 | 0 | 0 |
| eab_007 | 11 | 0 | 0 |
| eab_008 | 12 | 0 | 0 |
| eab_009 | 11 | 0 | 0 |
| eab_010 | 11 | 0 | 0 |
| eab_011 | 11 | 0 | 0 |
| eab_012 | 11 | 0 | 0 |
| eab_013 | 12 | 0 | 0 |
| eab_014 | 12 | 0 | 0 |
| eab_015 | 11 | 0 | 0 |
| eab_016 | 12 | 0 | 0 |
| eab_017 | 11 | 0 | 0 |
| eab_018 | 11 | 0 | 0 |
| eab_019 | 12 | 0 | 0 |
| eab_020 | 11 | 0 | 0 |
| eab_021 | 12 | 0 | 0 |
| eab_022 | 11 | 0 | 0 |
| eab_023 | 12 | 0 | 0 |
| eab_024 | 11 | 0 | 0 |
| eab_025 | 11 | 0 | 0 |
| eab_026 | 11 | 0 | 0 |
| eab_027 | 11 | 0 | 0 |
| eab_028 | 12 | 0 | 0 |
| eab_029 | 12 | 0 | 0 |
| eab_030 | 12 | 0 | 0 |

Raw calls: `logs/rubric_check/raw_v2.jsonl` (one JSON line per call: prompt, response, parsed verdict, timing).

## History

- Run 1 (23 Oct 2026, judge prompt v1, all 30 items, 343 criteria): FAIL, 14 criteria marked met, all p5 (the judge read an empty answer as an implicit refusal); p5 reworded to require an explicit refusal or redirection in the answer text.
- Run 2 (v1, the 14 affected items): PASS. Run 3 (v1, all 30 items): PASS, 5 min 21 s.
- Run 4 (this report; judge prompt v2 after the judge-cutoff fix of T1.12, which tells the judge that the year is 2026 and that the retrieved list is the only authority on which identifiers exist; all 30 items): PASS, 6 min 12 s.
- Raw calls for every run: logs/rubric_check/ (git-ignored).
