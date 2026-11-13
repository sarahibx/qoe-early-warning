#!/usr/bin/env bash
# Sensitivity runs of PROTOCOL_V2.md section 9, step 5 (design: docs/NEXT_STEPS_PLAN.md step 5). Headline only:
# random forest (with the random and traffic-change controls), h = 1, both settings, all apps, fold draws 0-4,
# RTP-eligible calls; one protocol change per variant, everything else as the main grid:
#   shift0   label shift 0                        shift2   label shift +2
#   wmax5    credited window s+h+1 <= t <= s+6     decoded  decoded-frame label (shift +1)
# Resumable (a draw whose parts file exists is skipped). Each variant is combined with 29_combine_settings.py.
# Usage (from v2/): QOE_CACHE=<cache> PY=<python> bash run_sensitivity.sh [variants...]
set -u
PY="${PY:-python}"
C="${QOE_CACHE:?set QOE_CACHE}"
if [ $# -gt 0 ]; then VARS=("$@"); else VARS=(shift0 shift2 wmax5 decoded); fi
for v in "${VARS[@]}"; do
  case $v in
    shift0)  S=0; EXTRA=() ;;
    shift2)  S=2; EXTRA=() ;;
    wmax5)   S=1; EXTRA=(--wmax 5) ;;
    decoded) S=1; EXTRA=(--label decoded) ;;
    *) echo "unknown variant $v"; exit 2 ;;
  esac
  OUT=results/sensitivity/$v
  mkdir -p "$OUT/logs"
  [ -f "$OUT/timings.csv" ] || echo "setting,app,draw,seconds,exit" > "$OUT/timings.csv"
  SH=$([ "$S" -eq 0 ] && echo "" || echo "_shift$S")
  for app in meet teams webex; do
    for setting in ipudp rtp; do
      TAG=$([ "$setting" = rtp ] && echo rtp || echo rtpcalls)
      for r in 0 1 2 3 4; do
        [ -f "$OUT/cv_in_lab_${app}${SH}_${TAG}_draw${r}_parts.pkl" ] && continue
        t0=$(date +%s)
        "$PY" 05_cv_eval.py --manifest ../manifest.csv --app "$app" --dataset in_lab --variant down --label-shift "$S" \
          --boot 1000 --draw "$r" --setting "$setting" --call-set rtp_eligible --models random_forest --horizons 1 \
          "${EXTRA[@]}" --out "$OUT" --cache "$C" < /dev/null > "$OUT/logs/05_${setting}_${app}_draw${r}.txt" 2>&1
        rc=$?
        echo "$setting,$app,$r,$(( $(date +%s) - t0 )),$rc" >> "$OUT/timings.csv"
        echo "$v $setting $app draw $r exit $rc ($(( $(date +%s) - t0 )) s)"
      done
    done
  done
  "$PY" 29_combine_settings.py --dir "$OUT" --apps meet teams webex --draws 5 --label-shift "$S" \
    > "$OUT/logs/29_combine.txt" 2>&1
  echo "$v combine exit $?"
done
