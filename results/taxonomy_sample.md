# Failure-taxonomy sample: freeze record

Frozen 2026-11-07T22:02:46+03:00 (Türkiye time), before any transcript of the sample was read for coding. Repository at b75c5ae.

Manifest `results/taxonomy_sample.json`, SHA-256 `e192c7c32810a7f1f292dd7cf62d166caa85e37a5d44e149a6183245078e4ed9`. Each answer's SHA-256 and the source logs' hashes are in the manifest; `python bench/taxonomy.py verify` re-derives the draw from the logs.

## Rule

Frame: the rollouts of logs/matrix-open-v3 and logs/matrix-cleanroom-v3 (draft-0 rubric scores) that ended with a submitted answer. Rollouts that hit a limit without submitting never answered: they are reported as a census (bench/taxonomy.py census), not sampled. Strata: agent x condition. Per agent 15 rollouts, the 9 lowest-scoring plus 6 random as in Part 3.8, split as Open 5 lowest + 3 random and Clean-room 4 lowest + 3 random (32 Open and 28 Clean-room in all). Within a cell at most one rollout per item, so that a hard item does not fill a cell. Lowest: the cell's rollouts sorted by score, ties by a seeded random key. Random: the remaining rollouts in a seeded random order, skipping items already used in the cell. Generator: numpy.random.default_rng([7, cell index]) over the rollouts sorted by (item, epoch), with the cells sorted by (model, condition). Identifiers T01 to T60 follow a numpy.random.default_rng(7) permutation, so an identifier reveals neither the agent nor the stratum. Pilot: six rollouts outside the sample, drawn with default_rng([7, 99]) (Open: two below 0.6 and one at or above 0.6 that lost c4; Clean-room: three below 0.6), used only to test the codebook and not counted in the results.

## Frame and sample per agent and condition

| agent | condition | rollouts | never answered (census) | submitted (frame) | of these below 0.6 | sampled lowest | sampled random | sampled below 0.6 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| muse | open | 195 | 5 | 190 | 7 | 5 | 3 | 5 |
| muse | cleanroom | 40 | 13 | 27 | 8 | 4 | 3 | 4 |
| nemotron | open | 195 | 0 | 195 | 9 | 5 | 3 | 5 |
| nemotron | cleanroom | 40 | 1 | 39 | 18 | 4 | 3 | 4 |
| ornith | open | 195 | 6 | 189 | 19 | 5 | 3 | 5 |
| ornith | cleanroom | 40 | 20 | 20 | 7 | 4 | 3 | 4 |
| qwen | open | 195 | 0 | 195 | 16 | 5 | 3 | 5 |
| qwen | cleanroom | 40 | 9 | 31 | 14 | 4 | 3 | 5 |

Total: 60 transcripts, 37 of them below 0.6. The lowest-scoring rollouts are over-represented on purpose, so shares in this sample describe the sampled failures; they are not prevalence estimates. Prevalence comes from the census.
