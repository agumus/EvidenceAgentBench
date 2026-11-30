# logs_public/

Inspect logs of the two main runs, one file per agent and run: `matrix-open/` (65 questions, three rollouts per question) and `matrix-cleanroom/` (40 questions, one rollout). They open with Inspect's log viewer or with `inspect_ai.log.read_eval_log`.

**Redacted.** `bench/redact_logs.py` removed every abstract from the tool results. Per record the PMID, date, journal, DOI, publication types and title remain. The system prompt, the agent's messages and tool calls, the submitted answer and the judge's decisions and explanations are kept. Where an agent copied a passage of ten or more words from a review abstract into its own text, the passage is replaced by a marker that says how many words were omitted; numeric estimates are kept.

**Filtered.** To keep the planned physician grading blind, every rollout of the 13 questions of the grading sample is removed from every file, together with its summary, its reduction and its id in the dataset header: 624 of 780 Open rollouts and 136 of 160 Clean-room rollouts remain. The results and usage statistics in each header are those of the complete run; a `_release_note` in the header's metadata says so. See `HELD_BACK.md`.

Not included: the raw logs (they contain fetched abstracts), the transcripts of the budget sensitivity run, and the decision files of the second and third judges.
