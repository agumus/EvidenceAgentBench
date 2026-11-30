# Clean-room budget sensitivity run: design and analysis plan

This plan was written on 7 November 2026, before the run started (01:37 Türkiye time) and before any of its
results existed. It was kept in the author's working notes, outside the repository, and was copied here on 20
November 2026 without change, so that the plan the report refers to can be read. The results are in
`results/cleanroom_budget.md` and `results/matrix-cleanroom-b80.md`; the analysis script is
`bench/compare_budget.py`. "Stage A" is the main run of the report (four agents, 40 messages).

## Question

In the Clean-room condition (tools limited to the review's search date, the review itself blocked), 43 of the 160 Stage A rollouts ended at the 40-message cap without an answer (ornith 20, muse 13, qwen 9, nemotron 1), on 24 of the 40 items. Do the agents fail there because the cap cuts them off before they would have answered (budget), because they never stop searching (no stopping behaviour), or because their answers are weak when they do answer (synthesis)?

## Design: what differs from the 40-message run, and why

- **Unchanged:** the 24 items (checked word for word against the 40-message run: question, active criteria, search date, review); the agent prompt (it still says "about 15 tool calls within 40 messages", so only the hard cap changes); the judge (gemma4:31b-mlx-ctx64k, grader_template_v2, rubric_scorer_v3); draft-0 rubrics; one rollout per agent and item.
- **message_limit 80** (was 40).
- **token_limit 3,000,000** (was 400,000). Inspect counts the whole context at every turn; the cut rollouts had used up to 288,000 tokens at 40 messages, so 80 messages could pass 1 million. The net only stops runaway loops.
- **time_limit 1,800 s** (was 900 s). nemotron's slowest 40-message rollout took 872 s.
- **Context window 131,072 tokens** (`-ctx128k` tags; was 65,536). At the cut the conversations already held about 23,000 to 40,000 tokens (text length / 3.5), so 80 messages would overflow 64K and Ollama would drop the oldest messages. Below 64K tokens the window size does not change the computation. Native windows: 262K (ornith, qwen), 131K (muse).
- **Agents:** ornith-1.5:35b, muse-glimmer, qwen3.8:27b, in that order (most cap hits first). nemotron is left out: one cap hit in 40 rollouts (not budget-bound), and with a 128K window it would not fit in memory beside the judge (88 GB at 64K, plus 27 GB for the judge, of 128 GB).
- Smoke test before the launch (1 item, ornith): the limits applied, the 128K model and the judge ran together, the restricted tools worked, scoring complete (1 min 48 s; log in `logs/smoke-b80/`, not part of the run).

## Analysis, fixed in advance

Per agent, on the 24 items, the 40-message run (Stage A, `logs/matrix-cleanroom-v3`) against the 80-message run:

1. Submitted rate, cap hits (now at 80), messages used.
2. Mean rubric score and the paired difference, with a cluster-bootstrap CI over reviews (1,000 resamples, seed 7). The 0.07 rule is not applied: this is a sensitivity analysis, not a ranking.
3. Rollouts that used more than 40 messages in the 80-message run would have been cut at 40: their count per agent is the budget-binding rate, and their scores show whether the extra room produced good answers.
4. Rollouts that still hit 80: no stopping behaviour within twice the budget.
5. Rollouts that submitted within 40 messages this time although the 40-message rollout was cut: sampling variation of a fresh rollout, not the budget.
6. Conversation length at the end (text / 3.5), to show that no rollout reached the 128K window.

Reading, fixed in advance:

- If most previously cut rollouts now submit between 41 and 80 messages and score near the agent's Open-condition level on the same items, the 40-message cap explains much of the Clean-room drop (budget).
- If they submit but score low, the drop is mainly synthesis under restricted search.
- If many still hit 80, the agents do not stop.

Caveats: one rollout per agent and item, so per-item differences are noisy; the comparison is within agents, not between them; the agent prompt's "40 messages" is part of the design (only the cap moves).
