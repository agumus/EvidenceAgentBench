# results/

Result tables of the runs reported in the paper. Each table exists as JSON and as Markdown; the failure coding is in CSV files. All scores use the draft-0 rubrics; the judge is named in each file.

**Filtered files.** To keep the planned physician grading blind, the rows and keys of the 13 questions of the grading sample are removed from the files marked "filtered" below. Each such file says so in its first lines: a `_release_note` key in JSON, a quoted paragraph in Markdown, a first line in CSV (read these CSV files with one skipped row). Pooled statistics still include all questions. `HELD_BACK.md` has the details and the hashes of the complete files.

| Files | What they hold | Release v0.9 |
|---|---|---|
| `matrix-open.*`, `matrix-open_audit.*` | Open condition, 65 questions, three rollouts, four agents: means with intervals, sub-scores, penalties, splits, per-question scores, paired comparisons; the tool-trace audit per rollout | filtered |
| `matrix-cleanroom.*`, `matrix-cleanroom_audit.*` | Clean-room condition, 40 questions, one rollout | filtered; the split by certainty withheld |
| `matrix-cleanroom-b80.*`, `matrix-cleanroom-b80_audit.*`, `cleanroom_budget.*` | The budget sensitivity run (80 messages on 24 questions) and its comparison with the main run | filtered; the split by certainty withheld |
| `judge2_cleanroom_laguna.*` | The Clean-room results under the second judge | filtered; the split by certainty withheld |
| `judge_agreement*.*` | Agreement of the second judge (`laguna-s-2.1`) and of the third (`ripple-preview:65b`, files ending in `_ripple`) with the judge of record, on the sampled answers, the Clean-room rollouts and the Open rollouts; `_no_p2` leaves the irrelevant-source penalty out | pooled, unchanged |
| `judge_panel*.*`, `judge_rankings_*.*` | Agreement within the panel of three judges; agent means and rankings under each judge | pooled, unchanged |
| `failure_taxonomy.*`, `taxonomy_census.json` | The failure analysis: coded classes, the census over every rollout, the wording labels, reliability | pooled; the lists of single rollouts filtered |
| `taxonomy_sample.*`, `taxonomy.csv`, `taxonomy_second_coder.csv`, `taxonomy_spotcheck.json` | The frozen sample of 60 coded transcripts, the codes of the two coders, the author's spot check | filtered: 46 of 60 transcripts |
| `taxonomy_c4_labels.csv` | The direction of every loss of the certainty-wording criterion | filtered: 236 of 284 labels |

Notes:

- The hash printed in `taxonomy_sample.md` is that of the complete sample file, which is withheld; `HELD_BACK.md` repeats it.
- Titles and headers were generated at run time and name the private log folders (for example `logs/matrix-open-v3`). "Part 3.8", "D14" and similar labels refer to the author's planning notes; "Stage A" means the main runs and "MVP" an earlier development run.
- The scripts that wrote these files are in `bench/`; they need the complete logs.
