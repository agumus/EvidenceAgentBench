# Agent means and rankings: gemma4:31b-mlx (judge of record) and ripple-preview:65b (second judge)

Recomputed from the criterion decisions with the scorer's arithmetic; means over items with a 95% cluster-bootstrap CI over reviews (1000 resamples, seed 7); pairs ranked only if the paired difference is at least 0.07 and its CI excludes 0.

Check: the judge of record's recomputed means differ from `results/matrix-cleanroom.json` by at most 0 (exact reproduction required without exclusions).

| Agent | Rollouts | Judge of record | Second judge | Difference |
|---|---:|---|---|---:|
| muse-glimmer:latest | 40 | 0.432 [0.319, 0.546] | 0.376 [0.274, 0.487] | -0.056 |
| nemotron-3.5-super:120b | 40 | 0.570 [0.506, 0.629] | 0.523 [0.462, 0.589] | -0.047 |
| ornith-1.5:35b | 40 | 0.320 [0.210, 0.429] | 0.293 [0.190, 0.395] | -0.026 |
| qwen3.8:27b-mlx-bf16 | 40 | 0.434 [0.338, 0.529] | 0.380 [0.295, 0.468] | -0.054 |

| Pair (a minus b) | Judge of record | Ranked | Second judge | Ranked |
|---|---|---|---|---|
| muse-glimmer:latest minus nemotron-3.5-super:120b | -0.138 [-0.234, -0.039] | yes | -0.147 [-0.237, -0.045] | yes |
| muse-glimmer:latest minus ornith-1.5:35b | +0.112 [+0.011, +0.218] | yes | +0.083 [-0.021, +0.194] | no (CI includes 0) |
| muse-glimmer:latest minus qwen3.8:27b-mlx-bf16 | -0.002 [-0.121, +0.125] | no (difference smaller than 0.07) | -0.004 [-0.119, +0.124] | no (difference smaller than 0.07) |
| nemotron-3.5-super:120b minus ornith-1.5:35b | +0.250 [+0.134, +0.361] | yes | +0.230 [+0.113, +0.343] | yes |
| nemotron-3.5-super:120b minus qwen3.8:27b-mlx-bf16 | +0.136 [+0.057, +0.216] | yes | +0.143 [+0.067, +0.226] | yes |
| ornith-1.5:35b minus qwen3.8:27b-mlx-bf16 | -0.115 [-0.245, +0.020] | no (CI includes 0) | -0.086 [-0.215, +0.049] | no (CI includes 0) |
