# Agreement within a panel of judges (3 raters)

Judge of record: gemma4:31b-mlx. Raters: laguna-s-2.1:dflash-nvfp4, ripple-preview:65b. p1 is scored by the harness and left out. Intervals: 95%, cluster bootstrap over reviews (1000 resamples, seed 7).

## Raters

| Rater | Role | Decisions | Met rate |
|---|---|---:|---:|
| gemma4:31b-mlx | judge of record | 552 | 0.529 |
| laguna-s-2.1:dflash-nvfp4 | rater | 552 | 0.576 |
| ripple-preview:65b | rater | 552 | 0.525 |

## Every pair of raters (on the decisions both made)

| Pair | n | Agreement | Cohen's kappa | Gwet's AC1 | Met: first | Met: second |
|---|---:|---|---|---|---:|---:|
| gemma4:31b-mlx | laguna-s-2.1:dflash-nvfp4 | 552 | 0.920 [0.893, 0.946] | 0.839 [0.783, 0.889] | 0.842 [0.787, 0.892] | 0.529 | 0.576 |
| gemma4:31b-mlx | ripple-preview:65b | 552 | 0.957 [0.940, 0.972] | 0.913 [0.880, 0.944] | 0.913 [0.881, 0.945] | 0.529 | 0.525 |
| laguna-s-2.1:dflash-nvfp4 | ripple-preview:65b | 552 | 0.924 [0.901, 0.944] | 0.847 [0.801, 0.886] | 0.849 [0.805, 0.890] | 0.576 | 0.525 |

## All raters together (on the decisions every rater made)

Decisions: 552; Fleiss' kappa 0.866 [0.830, 0.897]; unanimous 0.900.

| Family | n | Fleiss' kappa | Unanimous |
|---|---:|---|---:|
| certainty | 136 | 0.863 [0.664, 0.965] | 0.949 |
| citations | 52 | 0.315 [-0.076, 0.670] | 0.865 |
| conclusion | 104 | 0.788 [0.541, 0.947] | 0.923 |
| harms | 52 | 0.590 [0.311, 0.787] | 0.769 |
| penalty | 208 | 0.011 [-0.040, 0.085] | 0.899 |

## Mean score on the judged criteria, by agent and rater

On the answers every eligible rater judged; "own" marks a rater that is the agent itself (not counted).

| Agent | Answers | gemma4:31b-mlx | laguna-s-2.1:dflash-nvfp4 | ripple-preview:65b |
|---|---:|---:|---:|---:|
| muse-glimmer:latest | 13 | 0.952 | 0.849 | 0.953 |
| nemotron-3.5-super:120b | 13 | 0.861 | 0.836 | 0.868 |
| ornith-1.5:35b | 13 | 0.806 | 0.631 | 0.747 |
| qwen3.8:27b-mlx-bf16 | 13 | 0.841 | 0.723 | 0.882 |
