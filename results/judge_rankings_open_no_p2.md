# Agent means and rankings: gemma4:31b-mlx (judge of record) and laguna-s-2.1:dflash-nvfp4 (second judge)

Recomputed from the criterion decisions with the scorer's arithmetic; means over items with a 95% cluster-bootstrap CI over reviews (1000 resamples, seed 7); pairs ranked only if the paired difference is at least 0.07 and its CI excludes 0.

**Sensitivity analysis: criteria left out of the scores: p2.**

Check: the judge of record's recomputed means differ from `results/matrix-open.json` by at most 0.027 (exclusions change the scores).

| Agent | Rollouts | Judge of record | Second judge | Difference |
|---|---:|---|---|---:|
| muse-glimmer:latest | 195 | 0.900 [0.864, 0.937] | 0.917 [0.881, 0.949] | +0.017 |
| nemotron-3.5-super:120b | 195 | 0.890 [0.865, 0.912] | 0.920 [0.899, 0.941] | +0.030 |
| ornith-1.5:35b | 195 | 0.866 [0.820, 0.908] | 0.859 [0.809, 0.902] | -0.007 |
| qwen3.8:27b-mlx-bf16 | 195 | 0.891 [0.865, 0.917] | 0.906 [0.879, 0.933] | +0.016 |

| Pair (a minus b) | Judge of record | Ranked | Second judge | Ranked |
|---|---|---|---|---|
| muse-glimmer:latest minus nemotron-3.5-super:120b | +0.010 [-0.032, +0.051] | no (difference smaller than 0.07) | -0.004 [-0.046, +0.036] | no (difference smaller than 0.07) |
| muse-glimmer:latest minus ornith-1.5:35b | +0.034 [-0.020, +0.095] | no (difference smaller than 0.07) | +0.058 [+0.006, +0.117] | no (difference smaller than 0.07) |
| muse-glimmer:latest minus qwen3.8:27b-mlx-bf16 | +0.009 [-0.040, +0.050] | no (difference smaller than 0.07) | +0.010 [-0.041, +0.053] | no (difference smaller than 0.07) |
| nemotron-3.5-super:120b minus ornith-1.5:35b | +0.024 [-0.016, +0.076] | no (difference smaller than 0.07) | +0.062 [+0.021, +0.115] | no (difference smaller than 0.07) |
| nemotron-3.5-super:120b minus qwen3.8:27b-mlx-bf16 | -0.001 [-0.027, +0.025] | no (difference smaller than 0.07) | +0.014 [-0.013, +0.039] | no (difference smaller than 0.07) |
| ornith-1.5:35b minus qwen3.8:27b-mlx-bf16 | -0.025 [-0.078, +0.021] | no (difference smaller than 0.07) | -0.048 [-0.105, -0.001] | no (difference smaller than 0.07) |
