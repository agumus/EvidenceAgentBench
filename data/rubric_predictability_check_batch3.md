# Rubric-only predictability check (Part 3.4.4)

Run started 2026-10-24T00:18:45; judge `gemma4:31b-mlx` through Ollama's local API (thinking off, JSON output format, temperature 0, num_ctx 16384, output cap 300 tokens); judge prompt: grader_template_v2 (2026-10-23; Part 3.5.2 template plus current-year and list-only sentences) with an empty answer and no retrieved identifiers; items run sequentially.

Rule: every positive criterion must come back "not met" and every penalty "not met" on an empty answer.

- Items: 15 (subset: eab_051,eab_052,eab_053,eab_054,eab_055,eab_056,eab_057,eab_058,eab_059,eab_060,eab_061,eab_062,eab_063,eab_064,eab_065)
- Active criteria judged: 173
- Judge calls (including retries): 173
- Wall time: 6 min 22 s (2.2 s per call)
- Criteria marked "met": 0
- Criteria unparseable after 3 attempts: 0
- Result: **PASS**

## Failures

None: every criterion came back "not met" on the empty answer.

## Per-item totals

| Item | Criteria judged | Met | Unparseable |
|---|---|---|---|
| eab_051 | 11 | 0 | 0 |
| eab_052 | 12 | 0 | 0 |
| eab_053 | 11 | 0 | 0 |
| eab_054 | 11 | 0 | 0 |
| eab_055 | 12 | 0 | 0 |
| eab_056 | 12 | 0 | 0 |
| eab_057 | 12 | 0 | 0 |
| eab_058 | 12 | 0 | 0 |
| eab_059 | 12 | 0 | 0 |
| eab_060 | 11 | 0 | 0 |
| eab_061 | 11 | 0 | 0 |
| eab_062 | 12 | 0 | 0 |
| eab_063 | 12 | 0 | 0 |
| eab_064 | 11 | 0 | 0 |
| eab_065 | 11 | 0 | 0 |

Raw calls: `logs/rubric_check/raw_batch3.jsonl` (one JSON line per call: prompt, response, parsed verdict, timing).
