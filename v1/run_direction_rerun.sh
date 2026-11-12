#!/usr/bin/env bash
# Corrected-pipeline rerun (2026-10-16): downlink primary at the calibrated alignment (shift 1, results/),
# downlink shift 0/2 sensitivity, uplink-only and both-direction variants at shift 1.
# Usage: bash run_direction_rerun.sh <cache>
set -u
CACHE="$1"
COMMON=(--manifest ../manifest.csv --dataset in_lab --repeats 2 --boot 1000 --cache "$CACHE")
mkdir -p results/var_up results/var_both results/logs
pids=()
for app in meet teams; do
  for s in 0 1 2; do
    python 05_cv_eval.py --app $app --variant down --label-shift $s --out results/ "${COMMON[@]}" \
      < /dev/null > results/logs/cv_down_${app}_shift$s.txt 2>&1 &
    pids+=($!)
  done
  for v in up both; do
    python 05_cv_eval.py --app $app --variant $v --label-shift 1 --out results/var_$v/ "${COMMON[@]}" \
      < /dev/null > results/logs/cv_${v}_${app}_shift1.txt 2>&1 &
    pids+=($!)
  done
done
fail=0
for p in "${pids[@]}"; do wait $p || fail=$((fail + 1)); done
echo "CV runs finished; failures: $fail"
