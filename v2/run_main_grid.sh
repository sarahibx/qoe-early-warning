#!/usr/bin/env bash
# Main grid of PROTOCOL_V2.md section 9: run 1 (ipudp) or run 2 (rtp).
# Every app x fold draw 0-4, horizons 1 3 5, all methods, RTP-eligible calls, received label, corrected window,
# downlink, label shift +1. Resumable: a draw whose per-call results file already exists is skipped.
# Usage (from v2/): QOE_CACHE=<cache> PY=<python> bash run_main_grid.sh <ipudp|rtp> [apps...]
# Then: python 29_combine_settings.py --dir results/main --apps meet teams webex --draws 5
set -u
SETTING="${1:?usage: run_main_grid.sh <ipudp|rtp> [apps...]}"
shift
if [ $# -gt 0 ]; then APPS=("$@"); else APPS=(meet teams webex); fi
PY="${PY:-python}"
C="${QOE_CACHE:?set QOE_CACHE to the feature-cache directory}"
OUT=results/main
mkdir -p "$OUT/logs"
TAG=$([ "$SETTING" = rtp ] && echo rtp || echo rtpcalls)
[ -f "$OUT/timings.csv" ] || echo "setting,app,draw,seconds,exit" > "$OUT/timings.csv"
fail=0
for app in "${APPS[@]}"; do
  for r in 0 1 2 3 4; do
    if [ -f "$OUT/cv_in_lab_${app}_shift1_${TAG}_draw${r}_parts.pkl" ]; then
      echo "skip $SETTING $app draw $r (done)"; continue
    fi
    t0=$(date +%s)
    "$PY" 05_cv_eval.py --manifest ../manifest.csv --app "$app" --dataset in_lab --variant down --label-shift 1 \
      --boot 1000 --draw "$r" --setting "$SETTING" --call-set rtp_eligible --out "$OUT" --cache "$C" \
      < /dev/null > "$OUT/logs/05_${SETTING}_${app}_draw${r}.txt" 2>&1
    rc=$?
    echo "$SETTING,$app,$r,$(( $(date +%s) - t0 )),$rc" >> "$OUT/timings.csv"
    echo "$SETTING $app draw $r exit $rc ($(( $(date +%s) - t0 )) s)"
    [ $rc -ne 0 ] && fail=$((fail + 1))
  done
done
echo "done: $SETTING, failures: $fail"
