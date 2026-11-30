# Agent means and rankings: gemma4:31b-mlx (judge of record) and laguna-s-2.1:dflash-nvfp4 (second judge)

Recomputed from the criterion decisions with the scorer's arithmetic; means over items with a 95% cluster-bootstrap CI over reviews (1000 resamples, seed 7); pairs ranked only if the paired difference is at least 0.07 and its CI excludes 0.

Check: the judge of record's recomputed means differ from `results/matrix-open.json` by at most 0 (exact reproduction required without exclusions).

| Agent | Rollouts | Judge of record | Second judge | Difference |
|---|---:|---|---|---:|
| muse-glimmer:latest | 195 | 0.895 [0.855, 0.934] | 0.858 [0.820, 0.895] | -0.037 |
| nemotron-3.5-super:120b | 195 | 0.888 [0.865, 0.910] | 0.839 [0.806, 0.873] | -0.049 |
| ornith-1.5:35b | 195 | 0.839 [0.788, 0.882] | 0.757 [0.701, 0.804] | -0.081 |
| qwen3.8:27b-mlx-bf16 | 195 | 0.876 [0.850, 0.903] | 0.773 [0.732, 0.819] | -0.103 |

| Pair (a minus b) | Judge of record | Ranked | Second judge | Ranked |
|---|---|---|---|---|
| muse-glimmer:latest minus nemotron-3.5-super:120b | +0.007 [-0.039, +0.049] | no (difference smaller than 0.07) | +0.018 [-0.026, +0.063] | no (difference smaller than 0.07) |
| muse-glimmer:latest minus ornith-1.5:35b | +0.056 [-0.000, +0.119] | no (difference smaller than 0.07) | +0.100 [+0.044, +0.161] | yes |
| muse-glimmer:latest minus qwen3.8:27b-mlx-bf16 | +0.018 [-0.034, +0.063] | no (difference smaller than 0.07) | +0.085 [+0.030, +0.137] | yes |
| nemotron-3.5-super:120b minus ornith-1.5:35b | +0.050 [+0.009, +0.104] | no (difference smaller than 0.07) | +0.082 [+0.037, +0.132] | yes |
| nemotron-3.5-super:120b minus qwen3.8:27b-mlx-bf16 | +0.012 [-0.013, +0.038] | no (difference smaller than 0.07) | +0.066 [+0.023, +0.106] | no (difference smaller than 0.07) |
| ornith-1.5:35b minus qwen3.8:27b-mlx-bf16 | -0.038 [-0.093, +0.011] | no (difference smaller than 0.07) | -0.016 [-0.085, +0.042] | no (difference smaller than 0.07) |
