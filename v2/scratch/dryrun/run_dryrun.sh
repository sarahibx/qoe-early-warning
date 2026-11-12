#!/bin/sh
# Task 7 dry run of the v2 rerun (scratch, not results): fold draw 0, IP/UDP setting, received label, corrected
# window (the v2 defaults), downlink, label shift +1, all three apps, h = 1 3 5, every model and control.
# Steps run one after another so each one's wall time can be measured (scratch/dryrun/timings.csv).
# Usage (from v2/): sh scratch/dryrun/run_dryrun.sh
D=scratch/dryrun
C="${QOE_CACHE:?set QOE_CACHE to the feature-cache directory}"
M=../manifest.csv
COMMON="--variant down --label-shift 1"
mkdir -p $D/logs
echo "step,app,seconds,exit" > $D/timings.csv
step() {   # $1 = step name, $2 = app (or -), rest = command
  name=$1; app=$2; shift 2
  t0=$(date +%s)
  "$@" < /dev/null > "$D/logs/${name}_${app}.txt" 2>&1
  rc=$?
  echo "$name,$app,$(( $(date +%s) - t0 )),$rc" >> $D/timings.csv
  echo "$name $app exit $rc ($(( $(date +%s) - t0 )) s)"
}
for app in meet teams webex; do
  step 05_cv_eval $app python 05_cv_eval.py --manifest $M --app $app --dataset in_lab $COMMON --repeats 1 \
    --boot 1000 --out $D --cache $C
done
for app in meet teams webex; do
  step 20_lead_impairment $app python 20_lead_impairment.py --manifest $M --app $app --cache $C $COMMON --draw 0 --out $D
done
for app in meet teams webex; do
  step 21_multi_draw $app python 21_multi_draw.py --manifest $M --app $app --cache $C $COMMON --draw 0 --out $D
done
step 21_combine - python 21_multi_draw.py --combine --apps meet teams webex --draws 1 --out $D
for app in meet teams webex; do
  step 10_estimator $app python 10_estimator_baseline.py --manifest $M --cache $C --app $app $COMMON --draw 0 --out $D
done
step 11_transfer - python 11_transfer.py --manifest $M --cache $C --variant down --shift-meet 1 --shift-teams 1 \
  --draw 0 --out $D
step 09_featimp meet python 09_feature_importance.py --manifest $M --cache $C --app meet --h 1 $COMMON --draw 0 --out $D
step 22_combine - python 22_combine_draws.py --draws 1 --root $D --what estimator transfer featimp impairment
step 06_tables - python 06_make_tables.py $D
echo done > $D/done.txt
