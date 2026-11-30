#!/usr/bin/env bash
# Stage A matrix launcher (T3.1a): runs the Open task on every item for each agent model in turn, EPOCHS rollouts per item,
# with the local judge resident, a memory sampler and start/end markers, then writes the result tables.
#
# Usage (repo root, Ollama running, conda env eab active):
#   MODELS="qwen3.8:27b-mlx-bf16-ctx64k nemotron-3.5-super:120b-ctx64k muse-glimmer:latest-ctx64k" EPOCHS=3 LOGDIR=logs/matrix-open bench/run_matrix.sh
#   DRY_RUN=1 bench/run_matrix.sh            # print the commands only
#   EXTRA="--message-limit 80 --token-limit 3000000 --time-limit 1800" ...   # extra inspect eval options, e.g. the Clean-room
#     budget-sensitivity run (item 4, 7 Nov 2026); eval-level limits override the task's BUDGETS (inspect_ai/_eval/run.py)
# Every model tag must be a fixed-context variant (bench/ollama_variants.py): -ctx64k for the matrix, -ctx128k for long runs. The judge is fixed (JUDGE). Re-run a single model by
# setting MODELS to that tag; summarize.py merges all logs in LOGDIR and de-duplicates re-run samples by (model, item, epoch).
set -u
MODELS="${MODELS:-qwen3.8:27b-mlx-bf16-ctx64k nemotron-3.5-super:120b-ctx64k muse-glimmer:latest-ctx64k}"
EPOCHS="${EPOCHS:-3}"
LOGDIR="${LOGDIR:-logs/matrix-open}"
JUDGE="${JUDGE:-ollama/gemma4:31b-mlx-ctx64k}"
TASK="${TASK:-bench/evidence_bench.py@evidence_open}"
RESULTS="${RESULTS:-results/$(basename "$LOGDIR")}"
ITEMS="${ITEMS:-data/items.json}"   # pass a frozen copy so that a dataset edit during a long run cannot change the item set between models
DRY_RUN="${DRY_RUN:-0}"
EXTRA="${EXTRA:-}"                  # word-split on purpose (bash)

mkdir -p "$LOGDIR"
echo "matrix: task=$TASK items=$ITEMS epochs=$EPOCHS judge=$JUDGE logdir=$LOGDIR models=[$MODELS] extra=[$EXTRA]"
if [ "$DRY_RUN" = "1" ]; then
  for M in $MODELS; do
    echo "inspect eval $TASK --model ollama/$M -T items=$ITEMS -T judge=$JUDGE -T epochs=$EPOCHS --log-dir $LOGDIR --max-connections 1 --display plain $EXTRA"
  done
  exit 0
fi

( while true; do date '+%F %T'; ollama ps; echo; sleep 120; done ) >> "$LOGDIR/ollama_ps.log" 2>&1 &
SAMPLER=$!
trap 'kill $SAMPLER 2>/dev/null' EXIT

for M in $MODELS; do
  echo "=== $(date '+%F %T') start $M (epochs $EPOCHS, items $ITEMS, extra [$EXTRA]) ===" >> "$LOGDIR/console.log"
  # shellcheck disable=SC2086
  inspect eval "$TASK" --model "ollama/$M" -T items="$ITEMS" -T judge="$JUDGE" -T epochs="$EPOCHS" --log-dir "$LOGDIR" --max-connections 1 --display plain $EXTRA >> "$LOGDIR/console.log" 2>&1
  echo "=== $(date '+%F %T') end $M (exit $?) ===" >> "$LOGDIR/console.log"
done

python bench/summarize_log.py "$LOGDIR" --verbose > "$LOGDIR/summary.txt" 2>&1
python bench/summarize.py --logs "$LOGDIR" --out "$RESULTS" >> "$LOGDIR/console.log" 2>&1
python bench/audit.py --logs "$LOGDIR" --out "$RESULTS" >> "$LOGDIR/console.log" 2>&1
echo "MATRIX DONE $(date '+%F %T')" >> "$LOGDIR/console.log"
