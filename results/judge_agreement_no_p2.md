# Agreement between two judges: ollama/laguna-s-2.1:dflash-nvfp4-ctx64k against ollama/gemma4:31b-mlx-ctx64k (the judge of record)

Rubric version(s): draft-0. Answers: 169; judged criterion decisions compared: 1603 (p1 is scored by the harness and left out). Review clusters: 38. Intervals: 95%, cluster bootstrap over reviews.

Rollouts with no submitted answer were dropped: 43.

Criteria left out of every statistic (sensitivity analysis): p2.

| Scope | n | Agreement | Cohen's kappa | Gwet's AC1 | Macro-F1 |
|---|---:|---|---|---|---|
| All judged criteria | 1603 | 0.932 [0.913, 0.949] | 0.863 [0.823, 0.896] | 0.865 [0.827, 0.899] | 0.931 [0.911, 0.948] |

## By condition

| Condition | n | Agreement | Cohen's kappa | Gwet's AC1 | Macro-F1 | Met: record | Met: second |
|---|---:|---|---|---|---|---:|---:|
| evidence_cleanroom | 1103 | 0.923 [0.903, 0.941] | 0.838 [0.794, 0.878] | 0.853 [0.815, 0.889] | 0.919 [0.897, 0.939] | 0.384 | 0.389 |
| evidence_open | 500 | 0.952 [0.923, 0.976] | 0.901 [0.840, 0.951] | 0.907 [0.852, 0.953] | 0.950 [0.920, 0.975] | 0.584 | 0.596 |

## By family

| Family | n | Agreement | Cohen's kappa | Gwet's AC1 | Macro-F1 | Met: record | Met: second |
|---|---:|---|---|---|---|---:|---:|
| certainty | 427 | 0.937 [0.905, 0.965] | 0.851 [0.769, 0.918] | 0.890 [0.830, 0.939] | 0.926 [0.884, 0.959] | 0.689 | 0.700 |
| citations | 169 | 0.941 [0.896, 0.976] | 0.356 [0.000, 0.676] | 0.935 [0.883, 0.975] | 0.672 [0.479, 0.837] | 0.923 | 0.982 |
| conclusion | 338 | 0.891 [0.838, 0.933] | 0.774 [0.668, 0.858] | 0.788 [0.687, 0.873] | 0.887 [0.833, 0.929] | 0.571 | 0.609 |
| harms | 162 | 0.821 [0.741, 0.895] | 0.623 [0.439, 0.776] | 0.664 [0.511, 0.806] | 0.809 [0.710, 0.887] | 0.432 | 0.315 |
| penalty | 507 | 0.988 [0.979, 0.996] | 0.244 [-0.006, 0.540] | 0.988 [0.978, 0.996] | 0.622 [0.496, 0.770] | 0.006 | 0.010 |

## By criterion

| Criterion | n | Agreement | Cohen's kappa | Gwet's AC1 | Macro-F1 | Met: record | Met: second |
|---|---:|---|---|---|---|---:|---:|
| c1 | 169 | 0.905 [0.852, 0.951] | 0.685 [0.496, 0.830] | 0.865 [0.779, 0.933] | 0.842 [0.745, 0.915] | 0.840 | 0.793 |
| c2 | 169 | 0.876 [0.789, 0.948] | 0.736 [0.554, 0.888] | 0.769 [0.613, 0.905] | 0.866 [0.766, 0.944] | 0.302 | 0.426 |
| c3 | 169 | 0.964 [0.931, 0.990] | 0.864 [0.673, 0.967] | 0.952 [0.898, 0.987] | 0.932 [0.836, 0.984] | 0.846 | 0.846 |
| c4 | 169 | 0.876 [0.807, 0.937] | 0.750 [0.601, 0.871] | 0.753 [0.623, 0.875] | 0.875 [0.799, 0.935] | 0.444 | 0.473 |
| c5 | 89 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.854 | 0.854 |
| c6 | 169 | 0.941 [0.896, 0.976] | 0.356 [0.000, 0.676] | 0.935 [0.883, 0.975] | 0.672 [0.479, 0.837] | 0.923 | 0.982 |
| c7 | 162 | 0.821 [0.741, 0.895] | 0.623 [0.439, 0.776] | 0.664 [0.511, 0.806] | 0.809 [0.710, 0.887] | 0.432 | 0.315 |
| p3 | 169 | 0.964 [0.936, 0.988] | 0.233 [-0.019, 0.530] | 0.963 [0.931, 0.988] | 0.616 [0.487, 0.765] | 0.018 | 0.030 |
| p4 | 169 | 1.000 [1.000, 1.000] | n/a | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.000 | 0.000 |
| p5 | 169 | 1.000 [1.000, 1.000] | n/a | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.000 | 0.000 |

## Direction of the disagreements

Second judge says met where the judge of record says not met: 60. The reverse: 49. Both met: 667; neither: 827.

## By agent (mean score on the judged criteria; p1 is the same under both judges)

| Agent | Decisions | Agreement | Score: judge of record | Score: second judge | Difference |
|---|---:|---|---:|---:|---:|
| ollama/muse-glimmer:latest-ctx64k | 379 | 0.934 [0.907, 0.959] | 0.741 | 0.744 | +0.002 |
| ollama/nemotron-3.5-super:120b-ctx64k | 492 | 0.931 [0.906, 0.952] | 0.660 | 0.679 | +0.018 |
| ollama/ornith-1.5:35b-ctx64k | 313 | 0.936 [0.902, 0.964] | 0.719 | 0.685 | -0.034 |
| ollama/qwen3.8:27b-mlx-bf16-ctx64k | 419 | 0.928 [0.898, 0.958] | 0.652 | 0.687 | +0.036 |
