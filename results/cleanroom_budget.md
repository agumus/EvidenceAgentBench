# Clean-room budget sensitivity: 40 against 80 messages

> Release v0.9, filtered file: 12 table rows on questions of the grading sample were removed. To keep the blinded physician grading blind, everything specific to the 13 questions of the grading sample is withheld until that grading is complete. Pooled statistics in this file still include those questions. See HELD_BACK.md.

Same agents, same 24 items (those with a cap hit at 40 messages in Stage A), one rollout each; base `logs/matrix-cleanroom-v3`, larger budget `logs/matrix-cleanroom-b80` (128K context windows, token net 3,000,000, 1,800 s; judge, prompt and draft-0 rubrics unchanged; top-p 0.95 against 1.0 in the base run, because Ollama was updated between the two runs: see the paper, Limitations). Analysis fixed before the run (`docs/cleanroom_budget_plan.md`). Paired differences: cluster bootstrap over reviews, 1000 resamples, seed 7.

## Per agent

| Agent | Submitted at 40 / 80 | Cap hits at 40 / 80 | Mean score at 40 | Mean score at 80 | Paired difference [95% CI] | Open condition, same items | Used more than 40 messages | Longest conversation |
|---|---|---|---|---|---|---|---|---|
| muse-glimmer:latest | 11 / 24 of 24 | 13 / 0 | 0.275 | 0.569 | +0.295 [+0.163, +0.410] | 0.884 | 11 (11 submitted) | about 55K tokens |
| ornith-1.5:35b | 4 / 17 of 24 | 20 / 7 | 0.113 | 0.400 | +0.286 [+0.167, +0.416] | 0.804 | 14 (7 submitted) | about 52K tokens |
| qwen3.8:27b-mlx-bf16 | 15 / 20 of 24 | 9 / 4 | 0.379 | 0.451 | +0.072 [-0.094, +0.238] | 0.857 | 14 (10 submitted) | about 69K tokens |

## Penalties and searches

| Agent | Answers with a penalty at 40 / 80 | Penalties at 80 | Searches per item at 40 / 80 |
|---|---|---|---|
| muse-glimmer:latest | 1 / 1 | p2 | 14.2 / 13.9 |
| ornith-1.5:35b | 8 / 6 | p1, p2, p5, p5, p5, p5 | 21.0 / 27.4 |
| qwen3.8:27b-mlx-bf16 | 1 / 3 | p1, p2, p5 | 17.4 / 24.8 |

## The rollouts cut at 40 messages: what happened with 80

| Agent | Cut at 40 | Finished within 40 this time (sampling variation) | Finished using more than 40 | Cut again at 80 | Their mean score at 40 | Their mean score at 80 |
|---|---|---|---|---|---|---|
| muse-glimmer:latest | 13 | 6 | 7 | 0 | 0.000 | 0.523 |
| ornith-1.5:35b | 20 | 7 | 6 | 7 | 0.018 | 0.358 |
| qwen3.8:27b-mlx-bf16 | 9 | 2 | 7 | 0 | 0.000 | 0.508 |

## Every rollout

| Agent | Item | At 40: submitted, messages, score | At 80: submitted, messages, searches, score |
|---|---|---|---|
| muse-glimmer:latest | eab_001 | yes, 36, 0.64 | yes, 24, 8, 0.64 |
| muse-glimmer:latest | eab_005 | yes, 22, 0.67 | yes, 22, 6, 0.67 |
| muse-glimmer:latest | eab_010 | yes, 38, 0.18 | yes, 33, 11, 0.73 |
| muse-glimmer:latest | eab_012 | yes, 28, 0.73 | yes, 18, 5, 0.73 |
| muse-glimmer:latest | eab_016 | no (cut), 40, 0.00 | yes, 58, 24, 0.67 |
| muse-glimmer:latest | eab_021 | yes, 39, 0.75 | yes, 46, 12, 0.75 |
| muse-glimmer:latest | eab_022 | no (cut), 40, 0.00 | yes, 52, 24, 0.00 |
| muse-glimmer:latest | eab_033 | no (cut), 40, 0.00 | yes, 34, 8, 0.64 |
| muse-glimmer:latest | eab_034 | no (cut), 40, 0.00 | yes, 71, 30, 0.64 |
| muse-glimmer:latest | eab_036 | yes, 38, 0.64 | yes, 52, 18, 0.64 |
| muse-glimmer:latest | eab_042 | yes, 28, 0.18 | yes, 28, 12, 0.18 |
| muse-glimmer:latest | eab_043 | no (cut), 40, 0.00 | yes, 30, 11, 0.73 |
| muse-glimmer:latest | eab_044 | yes, 40, 0.73 | yes, 45, 22, 0.45 |
| muse-glimmer:latest | eab_048 | yes, 34, 0.75 | yes, 42, 12, 0.75 |
| muse-glimmer:latest | eab_051 | no (cut), 40, 0.00 | yes, 41, 17, 0.18 |
| muse-glimmer:latest | eab_052 | no (cut), 40, 0.00 | yes, 39, 11, 0.75 |
| muse-glimmer:latest | eab_053 | no (cut), 40, 0.00 | yes, 48, 19, 0.36 |
| muse-glimmer:latest | eab_059 | no (cut), 40, 0.00 | yes, 38, 11, 0.67 |
| muse-glimmer:latest | eab_061 | no (cut), 40, 0.00 | yes, 40, 14, 0.36 |
| muse-glimmer:latest | eab_063 | no (cut), 40, 0.00 | yes, 22, 5, 0.50 |
| ornith-1.5:35b | eab_001 | no (cut), 40, 0.00 | yes, 23, 8, 0.64 |
| ornith-1.5:35b | eab_005 | no (cut), 38, 0.00 | yes, 38, 19, 0.58 |
| ornith-1.5:35b | eab_010 | no (cut), 38, 0.00 | no (cut), 79, 53, 0.00 |
| ornith-1.5:35b | eab_012 | yes, 22, 0.64 | yes, 45, 22, 0.64 |
| ornith-1.5:35b | eab_016 | no (cut), 40, 0.00 | yes, 37, 17, 0.67 |
| ornith-1.5:35b | eab_021 | no (cut), 40, 0.00 | yes, 48, 22, 0.75 |
| ornith-1.5:35b | eab_022 | no (cut), 38, 0.00 | no (cut), 62, 37, 0.00 |
| ornith-1.5:35b | eab_033 | yes, 40, 0.64 | yes, 18, 5, 0.64 |
| ornith-1.5:35b | eab_034 | no (cut), 40, 0.00 | yes, 46, 23, 0.64 |
| ornith-1.5:35b | eab_036 | no (cut), 39, 0.00 | no (cut), 79, 56, 0.00 |
| ornith-1.5:35b | eab_042 | no (cut), 38, 0.00 | yes, 31, 15, 0.00 |
| ornith-1.5:35b | eab_043 | no (cut), 40, 0.00 | no (cut), 79, 56, 0.00 |
| ornith-1.5:35b | eab_044 | no (cut), 39, 0.00 | yes, 49, 28, 0.18 |
| ornith-1.5:35b | eab_048 | no (cut), 40, 0.00 | no (cut), 79, 53, 0.00 |
| ornith-1.5:35b | eab_051 | no (cut), 40, 0.00 | no (cut), 80, 39, 0.00 |
| ornith-1.5:35b | eab_052 | no (cut), 40, 0.00 | yes, 42, 21, 0.17 |
| ornith-1.5:35b | eab_053 | no (cut), 38, 0.00 | no (cut), 80, 55, 0.00 |
| ornith-1.5:35b | eab_059 | no (cut), 39, 0.00 | yes, 38, 14, 0.75 |
| ornith-1.5:35b | eab_061 | no (cut), 40, 0.36 | yes, 34, 17, 0.73 |
| ornith-1.5:35b | eab_063 | yes, 11, 0.42 | yes, 37, 17, 0.50 |
| qwen3.8:27b-mlx-bf16 | eab_001 | yes, 19, 0.64 | yes, 29, 12, 0.64 |
| qwen3.8:27b-mlx-bf16 | eab_005 | yes, 36, 0.42 | yes, 21, 7, 0.58 |
| qwen3.8:27b-mlx-bf16 | eab_010 | no (cut), 40, 0.00 | yes, 46, 27, 0.73 |
| qwen3.8:27b-mlx-bf16 | eab_012 | no (cut), 39, 0.00 | yes, 17, 6, 0.73 |
| qwen3.8:27b-mlx-bf16 | eab_016 | yes, 16, 0.67 | yes, 63, 38, 0.67 |
| qwen3.8:27b-mlx-bf16 | eab_021 | yes, 18, 0.75 | yes, 27, 10, 0.75 |
| qwen3.8:27b-mlx-bf16 | eab_022 | no (cut), 39, 0.00 | yes, 43, 24, 0.45 |
| qwen3.8:27b-mlx-bf16 | eab_033 | yes, 40, 0.64 | yes, 14, 5, 0.64 |
| qwen3.8:27b-mlx-bf16 | eab_034 | yes, 40, 0.64 | yes, 46, 23, 0.45 |
| qwen3.8:27b-mlx-bf16 | eab_036 | yes, 38, 0.36 | no (cut), 80, 55, 0.00 |
| qwen3.8:27b-mlx-bf16 | eab_042 | no (cut), 40, 0.00 | yes, 43, 24, 0.18 |
| qwen3.8:27b-mlx-bf16 | eab_043 | yes, 19, 0.45 | yes, 30, 17, 0.36 |
| qwen3.8:27b-mlx-bf16 | eab_044 | yes, 37, 0.45 | no (cut), 80, 49, 0.00 |
| qwen3.8:27b-mlx-bf16 | eab_048 | yes, 31, 0.75 | no (cut), 80, 48, 0.00 |
| qwen3.8:27b-mlx-bf16 | eab_051 | no (cut), 39, 0.00 | yes, 45, 24, 0.73 |
| qwen3.8:27b-mlx-bf16 | eab_052 | yes, 36, 0.75 | yes, 21, 9, 0.67 |
| qwen3.8:27b-mlx-bf16 | eab_053 | no (cut), 40, 0.00 | yes, 44, 23, 0.36 |
| qwen3.8:27b-mlx-bf16 | eab_059 | yes, 31, 0.67 | yes, 64, 34, 0.25 |
| qwen3.8:27b-mlx-bf16 | eab_061 | no (cut), 39, 0.00 | yes, 67, 35, 0.45 |
| qwen3.8:27b-mlx-bf16 | eab_063 | yes, 19, 0.50 | yes, 29, 12, 0.50 |
