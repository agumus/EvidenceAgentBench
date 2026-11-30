# Agreement within a panel of judges (3 raters)

Judge of record: gemma4:31b-mlx. Raters: laguna-s-2.1:dflash-nvfp4, ripple-preview:65b. p1 is scored by the harness and left out. Intervals: 95%, cluster bootstrap over reviews (1000 resamples, seed 7).

Rollouts with no submitted answer dropped: those listed in logs/judge2-cleanroom-src/unanswered.json (43).

## Raters

| Rater | Role | Decisions | Met rate |
|---|---|---:|---:|
| gemma4:31b-mlx | judge of record | 1772 | 0.405 |
| laguna-s-2.1:dflash-nvfp4 | rater | 1772 | 0.451 |
| ripple-preview:65b | rater | 1772 | 0.386 |

## Every pair of raters (on the decisions both made)

| Pair | n | Agreement | Cohen's kappa | Gwet's AC1 | Met: first | Met: second |
|---|---:|---|---|---|---:|---:|
| gemma4:31b-mlx | laguna-s-2.1:dflash-nvfp4 | 1772 | 0.898 [0.882, 0.915] | 0.793 [0.758, 0.827] | 0.801 [0.769, 0.834] | 0.405 | 0.451 |
| gemma4:31b-mlx | ripple-preview:65b | 1772 | 0.945 [0.933, 0.956] | 0.884 [0.860, 0.908] | 0.894 [0.872, 0.917] | 0.405 | 0.386 |
| laguna-s-2.1:dflash-nvfp4 | ripple-preview:65b | 1772 | 0.906 [0.887, 0.922] | 0.808 [0.769, 0.841] | 0.817 [0.780, 0.848] | 0.451 | 0.386 |

## All raters together (on the decisions every rater made)

Decisions: 1772; Fleiss' kappa 0.828 [0.800, 0.855]; unanimous 0.875.

| Family | n | Fleiss' kappa | Unanimous |
|---|---:|---|---:|
| certainty | 427 | 0.840 [0.773, 0.897] | 0.895 |
| citations | 169 | 0.270 [-0.028, 0.527] | 0.929 |
| conclusion | 338 | 0.798 [0.705, 0.866] | 0.852 |
| harms | 162 | 0.685 [0.539, 0.798] | 0.784 |
| penalty | 676 | 0.117 [0.031, 0.211] | 0.882 |

## Mean score on the judged criteria, by agent and rater

On the answers every eligible rater judged; "own" marks a rater that is the agent itself (not counted).

| Agent | Answers | gemma4:31b-mlx | laguna-s-2.1:dflash-nvfp4 | ripple-preview:65b |
|---|---:|---:|---:|---:|
| muse-glimmer:latest | 40 | 0.741 | 0.618 | 0.686 |
| nemotron-3.5-super:120b | 52 | 0.653 | 0.527 | 0.620 |
| ornith-1.5:35b | 33 | 0.719 | 0.548 | 0.654 |
| qwen3.8:27b-mlx-bf16 | 44 | 0.643 | 0.530 | 0.606 |
