# Agreement between two judges: ollama/laguna-s-2.1:dflash-nvfp4-ctx64k against ollama/gemma4:31b-mlx-ctx64k (the judge of record)

Rubric version(s): draft-0. Answers: 52; judged criterion decisions compared: 500 (p1 is scored by the harness and left out). Review clusters: 13. Intervals: 95%, cluster bootstrap over reviews.

Criteria left out of every statistic (sensitivity analysis): p2.

| Scope | n | Agreement | Cohen's kappa | Gwet's AC1 | Macro-F1 |
|---|---:|---|---|---|---|
| All judged criteria | 500 | 0.952 [0.923, 0.976] | 0.901 [0.840, 0.951] | 0.907 [0.852, 0.953] | 0.950 [0.920, 0.975] |

## By condition

| Condition | n | Agreement | Cohen's kappa | Gwet's AC1 | Macro-F1 | Met: record | Met: second |
|---|---:|---|---|---|---|---:|---:|
| evidence_open | 500 | 0.952 [0.923, 0.976] | 0.901 [0.840, 0.951] | 0.907 [0.852, 0.953] | 0.950 [0.920, 0.975] | 0.584 | 0.596 |

## By family

| Family | n | Agreement | Cohen's kappa | Gwet's AC1 | Macro-F1 | Met: record | Met: second |
|---|---:|---|---|---|---|---:|---:|
| certainty | 136 | 0.963 [0.919, 1.000] | 0.844 [0.560, 1.000] | 0.952 [0.892, 1.000] | 0.922 [0.780, 1.000] | 0.860 | 0.868 |
| citations | 52 | 0.885 [0.769, 0.981] | 0.361 [0.000, 0.835] | 0.860 [0.710, 0.977] | 0.668 [0.441, 0.917] | 0.846 | 0.962 |
| conclusion | 104 | 0.952 [0.875, 1.000] | 0.788 [0.339, 1.000] | 0.938 [0.823, 1.000] | 0.894 [0.656, 1.000] | 0.846 | 0.894 |
| harms | 52 | 0.865 [0.730, 0.981] | 0.640 [0.285, 0.936] | 0.788 [0.508, 0.966] | 0.816 [0.612, 0.968] | 0.827 | 0.692 |
| penalty | 156 | 0.994 [0.981, 1.000] | 0.000 [0.000, 0.000] | 0.994 [0.980, 1.000] | 0.498 [0.495, 1.000] | 0.000 | 0.006 |

## By criterion

| Criterion | n | Agreement | Cohen's kappa | Gwet's AC1 | Macro-F1 | Met: record | Met: second |
|---|---:|---|---|---|---|---:|---:|
| c1 | 52 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.942 | 0.942 |
| c2 | 52 | 0.904 [0.750, 1.000] | 0.706 [0.270, 1.000] | 0.858 [0.574, 1.000] | 0.851 [0.590, 1.000] | 0.750 | 0.846 |
| c3 | 52 | 0.981 [0.942, 1.000] | 0.790 [0.000, 1.000] | 0.979 [0.931, 1.000] | 0.895 [0.490, 1.000] | 0.962 | 0.942 |
| c4 | 52 | 0.923 [0.827, 1.000] | 0.770 [0.543, 1.000] | 0.885 [0.702, 1.000] | 0.885 [0.770, 1.000] | 0.769 | 0.808 |
| c5 | 32 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.844 | 0.844 |
| c6 | 52 | 0.885 [0.769, 0.981] | 0.361 [0.000, 0.835] | 0.860 [0.710, 0.977] | 0.668 [0.441, 0.917] | 0.846 | 0.962 |
| c7 | 52 | 0.865 [0.730, 0.981] | 0.640 [0.285, 0.936] | 0.788 [0.508, 0.966] | 0.816 [0.612, 0.968] | 0.827 | 0.692 |
| p3 | 52 | 0.981 [0.942, 1.000] | 0.000 [0.000, 0.000] | 0.980 [0.939, 1.000] | 0.495 [0.485, 1.000] | 0.000 | 0.019 |
| p4 | 52 | 1.000 [1.000, 1.000] | n/a | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.000 | 0.000 |
| p5 | 52 | 1.000 [1.000, 1.000] | n/a | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.000 | 0.000 |

## Direction of the disagreements

Second judge says met where the judge of record says not met: 15. The reverse: 9. Both met: 283; neither: 193.

## By agent (mean score on the judged criteria; p1 is the same under both judges)

| Agent | Decisions | Agreement | Score: judge of record | Score: second judge | Difference |
|---|---:|---|---:|---:|---:|
| ollama/muse-glimmer:latest-ctx64k | 125 | 0.960 [0.918, 1.000] | 0.952 | 0.980 | +0.027 |
| ollama/nemotron-3.5-super:120b-ctx64k | 125 | 0.952 [0.925, 0.976] | 0.861 | 0.915 | +0.054 |
| ollama/ornith-1.5:35b-ctx64k | 125 | 0.936 [0.879, 0.976] | 0.806 | 0.769 | -0.037 |
| ollama/qwen3.8:27b-mlx-bf16-ctx64k | 125 | 0.960 [0.921, 0.992] | 0.841 | 0.882 | +0.040 |
