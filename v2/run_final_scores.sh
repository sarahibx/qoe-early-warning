#!/usr/bin/env bash
# Score store for the final-report experiments (42_score_store.py): Meet and Teams, both settings, fold draws 0-4,
# h = 1 3 5, every run verified against the main grid; then the shuffled-label negative control (IP/UDP, h = 1).
# Resumable. Usage (from v2/): QOE_CACHE=<cache> PY=<python> bash run_final_scores.sh
set -u
PY="${PY:-python}"
C="${QOE_CACHE:?set QOE_CACHE}"
OUT=results/final/scores
mkdir -p "$OUT/logs"
[ -f "$OUT/timings.csv" ] || echo "run,seconds,exit" > "$OUT/timings.csv"
go() {  # tag, args...
  local tag=$1; shift
  [ -f "$OUT/$tag.pkl" ] && { echo "skip $tag"; return; }
  local t0=$(date +%s)
  "$PY" 42_score_store.py "$@" --cache "$C" < /dev/null > "$OUT/logs/$tag.txt" 2>&1
  local rc=$?
  echo "$tag,$(( $(date +%s) - t0 )),$rc" >> "$OUT/timings.csv"
  echo "$tag exit $rc ($(( $(date +%s) - t0 )) s): $(tail -1 "$OUT/logs/$tag.txt")"
}
for app in meet teams; do
  for s in ipudp rtp; do
    for r in 0 1 2 3 4; do go "${app}_${s}_draw$r" --app $app --setting $s --draw $r --verify; done
  done
done
for app in meet teams; do
  for r in 0 1 2 3 4; do go "${app}_ipudp_shuffle_draw$r" --app $app --setting ipudp --draw $r --horizons 1 --shuffle; done
done
