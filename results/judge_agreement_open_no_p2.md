# Agreement between two judges: ollama/laguna-s-2.1:dflash-nvfp4-ctx64k against ollama/gemma4:31b-mlx-ctx64k (the judge of record)

Rubric version(s): draft-0. Answers: 769; judged criterion decisions compared: 7278 (p1 is scored by the harness and left out). Review clusters: 50. Intervals: 95%, cluster bootstrap over reviews.

Rollouts with no submitted answer were dropped: 11.

Criteria left out of every statistic (sensitivity analysis): p2.

| Scope | n | Agreement | Cohen's kappa | Gwet's AC1 | Macro-F1 |
|---|---:|---|---|---|---|
| All judged criteria | 7278 | 0.962 [0.955, 0.968] | 0.920 [0.906, 0.933] | 0.928 [0.915, 0.940] | 0.960 [0.953, 0.966] |

## By condition

| Condition | n | Agreement | Cohen's kappa | Gwet's AC1 | Macro-F1 | Met: record | Met: second |
|---|---:|---|---|---|---|---:|---:|
| evidence_open | 7278 | 0.962 [0.955, 0.968] | 0.920 [0.906, 0.933] | 0.928 [0.915, 0.940] | 0.960 [0.953, 0.966] | 0.607 | 0.620 |

## By family

| Family | n | Agreement | Cohen's kappa | Gwet's AC1 | Macro-F1 | Met: record | Met: second |
|---|---:|---|---|---|---|---:|---:|
| certainty | 1943 | 0.964 [0.953, 0.975] | 0.830 [0.781, 0.876] | 0.955 [0.939, 0.969] | 0.915 [0.891, 0.938] | 0.884 | 0.879 |
| citations | 769 | 0.887 [0.848, 0.921] | 0.251 [0.128, 0.361] | 0.868 [0.812, 0.911] | 0.610 [0.543, 0.670] | 0.866 | 0.977 |
| conclusion | 1538 | 0.971 [0.953, 0.986] | 0.785 [0.644, 0.892] | 0.966 [0.945, 0.984] | 0.892 [0.821, 0.946] | 0.916 | 0.938 |
| harms | 721 | 0.936 [0.900, 0.970] | 0.773 [0.644, 0.881] | 0.911 [0.850, 0.961] | 0.886 [0.820, 0.940] | 0.857 | 0.807 |
| penalty | 2307 | 0.988 [0.982, 0.993] | 0.174 [-0.001, 0.340] | 0.988 [0.981, 0.993] | 0.585 [0.497, 0.669] | 0.002 | 0.013 |

## By criterion

| Criterion | n | Agreement | Cohen's kappa | Gwet's AC1 | Macro-F1 | Met: record | Met: second |
|---|---:|---|---|---|---|---:|---:|
| c1 | 769 | 0.991 [0.985, 0.996] | 0.852 [0.745, 0.927] | 0.990 [0.983, 0.996] | 0.926 [0.872, 0.964] | 0.969 | 0.967 |
| c2 | 769 | 0.951 [0.915, 0.979] | 0.757 [0.589, 0.896] | 0.938 [0.892, 0.974] | 0.878 [0.791, 0.948] | 0.863 | 0.908 |
| c3 | 769 | 0.992 [0.986, 0.997] | 0.663 [0.398, 0.841] | 0.992 [0.985, 0.997] | 0.831 [0.699, 0.920] | 0.988 | 0.988 |
| c4 | 769 | 0.918 [0.889, 0.947] | 0.792 [0.730, 0.855] | 0.865 [0.805, 0.917] | 0.896 [0.865, 0.927] | 0.737 | 0.723 |
| c5 | 405 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.965 | 0.965 |
| c6 | 769 | 0.887 [0.848, 0.921] | 0.251 [0.128, 0.361] | 0.868 [0.812, 0.911] | 0.610 [0.543, 0.670] | 0.866 | 0.977 |
| c7 | 721 | 0.936 [0.900, 0.970] | 0.773 [0.644, 0.881] | 0.911 [0.850, 0.961] | 0.886 [0.820, 0.940] | 0.857 | 0.807 |
| p3 | 769 | 0.977 [0.963, 0.988] | 0.098 [0.000, 0.256] | 0.976 [0.961, 0.988] | 0.544 [0.492, 0.625] | 0.001 | 0.025 |
| p4 | 769 | 0.987 [0.979, 0.993] | 0.281 [-0.004, 0.568] | 0.987 [0.978, 0.993] | 0.640 [0.496, 0.784] | 0.004 | 0.014 |
| p5 | 769 | 1.000 [1.000, 1.000] | n/a | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.000 | 0.000 |

## Direction of the disagreements

Second judge says met where the judge of record says not met: 186. The reverse: 89. Both met: 4326; neither: 2677.

## By agent (mean score on the judged criteria; p1 is the same under both judges)

| Agent | Decisions | Agreement | Score: judge of record | Score: second judge | Difference |
|---|---:|---|---:|---:|---:|
| ollama/muse-glimmer:latest-ctx64k | 1798 | 0.969 [0.959, 0.979] | 0.927 | 0.940 | +0.013 |
| ollama/nemotron-3.5-super:120b-ctx64k | 1845 | 0.960 [0.951, 0.970] | 0.893 | 0.923 | +0.030 |
| ollama/ornith-1.5:35b-ctx64k | 1790 | 0.962 [0.950, 0.973] | 0.902 | 0.894 | -0.008 |
| ollama/qwen3.8:27b-mlx-bf16-ctx64k | 1845 | 0.958 [0.949, 0.967] | 0.899 | 0.914 | +0.016 |
