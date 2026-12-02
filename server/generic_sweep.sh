#!/usr/bin/env bash
# Generic sweep leg on the server: <solver> <n_configs> <seed> <base_csv> <out_csv> [tag]
#
# Example:
#   bash server/generic_sweep.sh lns9 500 2026120206 best_base.csv submission_lns9.csv lns9
#
# Steps: generate configs -> run in parallel -> per-puzzle min over jsonl -> merge with the
# base program bank (every program re-validated) -> validate the result.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
PY=${PY:-python3}
SOLVER=$1
N=$2
SEED=$3
BASE=$4
OUT=$5
TAG=${6:-gen}
SLOTS=${SLOTS:-18}
LOG="sweeps/${TAG}.log"
CFGDIR="sweeps/cfgs_${TAG}"
OUTDIR="sweeps/${TAG}"
mkdir -p "$CFGDIR" "$OUTDIR" sweeps
echo "GENERIC ${TAG} START $(date) solver=${SOLVER} n=${N} base=${BASE}" > "$LOG"

$PY tools/sweep_grid.py --n "$N" --seed "$SEED" --out "${CFGDIR}/cfgs.jsonl" >> "$LOG" 2>&1
IDS=$($PY -c "import json;print(','.join(json.loads(l)['id'] for l in open('${CFGDIR}/cfgs.jsonl')))")
echo "$IDS" | tr ',' '\n' > "/tmp/ids_${TAG}.txt"
echo "=== ${TAG}: $(wc -l < /tmp/ids_${TAG}.txt) configs (${SOLVER}) ===" >> "$LOG"

xargs -a "/tmp/ids_${TAG}.txt" -P "$SLOTS" -I '{}' sh -c \
  "$PY tools/sweep_worker.py --solver ${SOLVER} --cfg-file ${CFGDIR}/cfgs.jsonl --ids {} --out-dir ${OUTDIR} >> ${OUTDIR}/log_{}.txt 2>&1"
echo "=== sweep done $(date), merging ===" >> "$LOG"

$PY tools/jsonl_to_csv.py --out "sweeps/${TAG}_candidate.csv" "${OUTDIR}"/*.jsonl >> "$LOG" 2>&1
$PY tools/merge_submissions.py --base "$BASE" --out "$OUT" "sweeps/${TAG}_candidate.csv" >> "$LOG" 2>&1 \
  || echo MERGE_FAIL >> "$LOG"
$PY tools/validate_submission.py --submission "$OUT" >> "$LOG" 2>&1 || true
echo "GENERIC ${TAG} DONE $(date)" >> "$LOG"
tail -12 "$LOG"
