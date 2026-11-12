#!/bin/sh
# one diagnostic-grid run into $OUT/<label>_<window>: $1 = label, $2 = window, $3 = app (draw 0, RF, h = 1 3 5; scratch)
out="$OUT/$1_$2"
mkdir -p "$out"
PYTHONPATH=. python 05_cv_eval.py --manifest ../manifest.csv --app "$3" --dataset in_lab --variant down \
  --label-shift 1 --label "$1" --window "$2" --repeats 1 --boot 1000 --models random_forest --horizons 1 3 5 \
  --out "$out" --cache "${QOE_CACHE:?set QOE_CACHE to the feature-cache directory}" > "$out/log_05_$3.txt" 2>&1
echo "$1 $2 $3 exit $?"
