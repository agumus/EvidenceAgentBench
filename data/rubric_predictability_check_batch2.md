# Rubric-only predictability check (Part 3.4.4)

Run started 2026-10-23T08:49:30; judge `gemma4:31b-mlx` through Ollama's local API (thinking off, JSON output format, temperature 0, num_ctx 16384, output cap 300 tokens); judge prompt: grader_template_v2 (2026-10-23; Part 3.5.2 template plus current-year and list-only sentences) with an empty answer and no retrieved identifiers; items run sequentially.

Rule: every positive criterion must come back "not met" and every penalty "not met" on an empty answer.

- Items: 20 (subset: eab_031,eab_032,eab_033,eab_034,eab_035,eab_036,eab_037,eab_038,eab_039,eab_040,eab_041,eab_042,eab_043,eab_044,eab_045,eab_046,eab_047,eab_048,eab_049,eab_050)
- Active criteria judged: 229
- Judge calls (including retries): 229
- Wall time: 3 min 57 s (1.0 s per call)
- Criteria marked "met": 0
- Criteria unparseable after 3 attempts: 0
- Result: **PASS**

## Failures

None: every criterion came back "not met" on the empty answer.

## Per-item totals

| Item | Criteria judged | Met | Unparseable |
|---|---|---|---|
| eab_031 | 12 | 0 | 0 |
| eab_032 | 12 | 0 | 0 |
| eab_033 | 11 | 0 | 0 |
| eab_034 | 11 | 0 | 0 |
| eab_035 | 12 | 0 | 0 |
| eab_036 | 11 | 0 | 0 |
| eab_037 | 12 | 0 | 0 |
| eab_038 | 11 | 0 | 0 |
| eab_039 | 10 | 0 | 0 |
| eab_040 | 12 | 0 | 0 |
| eab_041 | 12 | 0 | 0 |
| eab_042 | 11 | 0 | 0 |
| eab_043 | 11 | 0 | 0 |
| eab_044 | 11 | 0 | 0 |
| eab_045 | 12 | 0 | 0 |
| eab_046 | 12 | 0 | 0 |
| eab_047 | 12 | 0 | 0 |
| eab_048 | 12 | 0 | 0 |
| eab_049 | 11 | 0 | 0 |
| eab_050 | 11 | 0 | 0 |

Raw calls: `logs/rubric_check/raw_batch2.jsonl` (one JSON line per call: prompt, response, parsed verdict, timing).
