# Agent means and rankings: gemma4:31b-mlx (judge of record) and laguna-s-2.1:dflash-nvfp4 (second judge)

Recomputed from the criterion decisions with the scorer's arithmetic; means over items with a 95% cluster-bootstrap CI over reviews (1000 resamples, seed 7); pairs ranked only if the paired difference is at least 0.07 and its CI excludes 0.

**Sensitivity analysis: criteria left out of the scores: p2.**

Check: the judge of record's recomputed means differ from `results/matrix-cleanroom.json` by at most 0.0091 (exclusions change the scores).

| Agent | Rollouts | Judge of record | Second judge | Difference |
|---|---:|---|---|---:|
| muse-glimmer:latest | 40 | 0.432 [0.319, 0.546] | 0.463 [0.366, 0.568] | +0.032 |
| nemotron-3.5-super:120b | 40 | 0.579 [0.516, 0.637] | 0.585 [0.526, 0.639] | +0.006 |
| ornith-1.5:35b | 40 | 0.320 [0.210, 0.429] | 0.306 [0.203, 0.412] | -0.013 |
| qwen3.8:27b-mlx-bf16 | 40 | 0.443 [0.344, 0.534] | 0.490 [0.392, 0.581] | +0.047 |

| Pair (a minus b) | Judge of record | Ranked | Second judge | Ranked |
|---|---|---|---|---|
| muse-glimmer:latest minus nemotron-3.5-super:120b | -0.147 [-0.252, -0.042] | yes | -0.121 [-0.204, -0.031] | yes |
| muse-glimmer:latest minus ornith-1.5:35b | +0.112 [+0.011, +0.218] | yes | +0.157 [+0.049, +0.277] | yes |
| muse-glimmer:latest minus qwen3.8:27b-mlx-bf16 | -0.012 [-0.126, +0.112] | no (difference smaller than 0.07) | -0.027 [-0.142, +0.109] | no (difference smaller than 0.07) |
| nemotron-3.5-super:120b minus ornith-1.5:35b | +0.259 [+0.138, +0.373] | yes | +0.279 [+0.164, +0.396] | yes |
| nemotron-3.5-super:120b minus qwen3.8:27b-mlx-bf16 | +0.136 [+0.060, +0.220] | yes | +0.095 [+0.006, +0.195] | yes |
| ornith-1.5:35b minus qwen3.8:27b-mlx-bf16 | -0.124 [-0.250, +0.009] | no (CI includes 0) | -0.184 [-0.326, -0.033] | yes |
