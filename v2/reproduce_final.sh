#!/usr/bin/env bash
# One command for every table and figure of progress report 3 and the final-report experiments
# (docs/FINAL_EXPERIMENTS_PROTOCOL.md), from the raw vcaml in-lab release listed in ../manifest.csv.
# Fixed seeds throughout (fold draws 2000-2004, bootstrap 12345, see each *_meta.json); fold assignments are
# rebuilt deterministically and saved to results/final/folds.csv by the last step. Per-call feature caches are built
# from the raw files on first use. Steps whose outputs exist are skipped by the resumable runners.
# Usage (from v2/): QOE_CACHE=<cache dir> PY=<python> [VCAML_DATA=<folder holding in_lab_data/>] bash reproduce_final.sh
# The manifest (absolute paths, not in git) is built from VCAML_DATA when ../manifest.csv does not exist.
set -euo pipefail
PY="${PY:-python}"
C="${QOE_CACHE:?set QOE_CACHE to the feature-cache directory}"
M=../manifest.csv
export QOE_CACHE PY
t0=$(date +%s)
step() { echo "== $* ($(( $(date +%s) - t0 )) s)"; }

if [ ! -f "$M" ]; then
  step "manifest from the raw vcaml release"
  "$PY" 00_make_manifest.py --data-root "${VCAML_DATA:?set VCAML_DATA (no ../manifest.csv)}" --out "$M"
fi

step "main grid (protocol v2, both settings) and five-draw summary"
bash run_main_grid.sh ipudp
bash run_main_grid.sh rtp
"$PY" 29_combine_settings.py --dir results/main --apps meet teams webex --draws 5

step "H1, pre-onset state, event study, timelines, multiplicity"
"$PY" 30_h1_timing.py --manifest $M --cache "$C"
"$PY" 30_h1_timing.py --manifest $M --cache "$C" --gap 10
"$PY" 32_pre_onset_state.py --manifest $M --cache "$C"
"$PY" 39_event_study.py --manifest $M --cache "$C"
for app in meet teams; do "$PY" 31_timelines.py --manifest $M --cache "$C" --app $app; done
"$PY" 37_multiplicity.py

step "ablation, transfer, matched false alarms, recalibration"
for app in meet teams; do for s in ipudp rtp; do for r in 0 1 2 3 4; do
  "$PY" 33_ablation.py --manifest $M --cache "$C" --app $app --setting $s --draw $r; done; done; done
"$PY" 33_ablation.py --combine --draws 5
for r in 0 1 2 3 4; do "$PY" 34_transfer.py --manifest $M --cache "$C" --draw $r; done
"$PY" 34_transfer.py --combine --draws 5
for app in meet teams; do for r in 0 1 2 3 4; do
  "$PY" 36_matched_fa.py --scores --manifest $M --cache "$C" --app $app --draw $r; done; done
"$PY" 36_matched_fa.py --curves --draws 5 --manifest $M --cache "$C"
for r in 0 1 2 3 4; do "$PY" 38_recalibration.py --manifest $M --cache "$C" --draw $r; done
"$PY" 38_recalibration.py --combine --draws 5
"$PY" 35_onset_predictability.py

step "sensitivity analyses and small analyses"
bash run_sensitivity.sh
"$PY" 41_sensitivity_summary.py
"$PY" 40_small_analyses.py

step "final-report experiments: score store (verified against the main grid)"
bash run_final_scores.sh

step "Batch 1: T1 cluster bootstrap, T2 operating curve, T3 negative controls"
"$PY" 43_cluster_bootstrap.py
"$PY" 44_operating_curve.py
"$PY" 45_negative_controls.py

step "Batch 2: T4 decline start, T5 precedence (+ event study with B = 2000)"
"$PY" 46_decline_start.py
"$PY" 47_precedence.py
"$PY" 39_event_study.py --manifest $M --cache "$C" --boot 2000 --out results/final/event_study_b2000

step "Batch 3: T6 temporal baselines, T7 model families"
for app in meet teams; do for r in 0 1 2 3 4; do "$PY" 48_temporal_baselines.py --app $app --draw $r; done; done
"$PY" 48_temporal_baselines.py --combine
"$PY" 49_model_families.py

step "Batch 4: T8 error analysis (+ post hoc follow-up), T9 stratification"
"$PY" 50_error_analysis.py
"$PY" 51_fa_followup.py
"$PY" 35_onset_predictability.py --boot 2000 --out results/final/t9_stratification

step "Batch 5: T10 labelled target calls for transfer"
for r in 0 1 2 3 4; do "$PY" 52_transfer_labels.py --draw $r; done
"$PY" 52_transfer_labels.py --combine

step "Round 2: R1 low budgets, R7 baseline floor, R4 history length, R3 label-free calibration"
"$PY" 54_low_budget.py
"$PY" 55_baseline_floor.py
"$PY" 56_history_length.py
for r in 0 1 2 3 4; do "$PY" 57_labelfree_calibration.py --draw $r; done
"$PY" 57_labelfree_calibration.py --combine

step "Round 3: S1 receiver statistics, S2 adaptation around onsets, S3 label-free calibration within an application"
for r in 0 1 2 3 4; do "$PY" 60_receiver_stats.py --draw $r; done
"$PY" 60_receiver_stats.py --combine
"$PY" 61_adaptation_event_study.py
for r in 0 1 2 3 4; do "$PY" 62_labelfree_inapp.py --draw $r; done
"$PY" 62_labelfree_inapp.py --combine

step "Round 4: U1 operator visibility, U2 RTP equivalence, U3 operator view, U4 shift within an application"
"$PY" 64_visibility.py --build
for r in 0 1 2 3 4; do "$PY" 64_visibility.py --draw $r; done
"$PY" 64_visibility.py --combine
"$PY" 65_rtp_equivalence.py
"$PY" 66_operator_view.py
for r in 0 1 2 3 4; do "$PY" 67_throughput_shift.py --draw $r; done
"$PY" 67_throughput_shift.py --combine
# U5 (68_processing_cost.py) measures this machine's speed; run it alone on an idle machine, it is not reproduced
# bit for bit.

step "Round 2: R2 observation limit on the public MMSys 2024 emulated data (600-call sample, needs internet)"
"$PY" 58_mmsys_observation_limit.py --data none --out results/final/r2_mmsys --remote-sample 600

step "Round 6: W1 guaranteed thresholds, W3 lead model (re-reads the MMSys drop calls, needs internet), W2 adaptation, W5 operator view"
"$PY" 72_guaranteed_threshold.py
"$PY" 73_lead_model.py
"$PY" 74_unlabelled_adaptation.py --setting cross
"$PY" 74_unlabelled_adaptation.py --setting u4
"$PY" 75_operator_value.py
for s in inapp cross u4; do "$PY" 76_relative_features.py --setting $s; done   # V1
# W2 --setting realworld needs the U6b real-world feature cache (70_realworld_alarms.py and the real-world archive);
# W6 (71_dataset_samples.py) reads two remote archives. Both are run by hand. The W4 benchmark has its own
# reproduction: benchmark/make_reference.py.
# X1 step 1 (77_testbed_feasibility.py --run, then --diagnose) reads 1,500 calls of the MMSys 2024 testbed set
# remotely (about 1 h 45 min); run by hand. The sample list x1_sample.csv is fixed in git (do not rerun --sample).
# X1 step 2 (78_testbed_warning.py --lag, --run, --summary) reads the step 1 per-second cache; run by hand after it.
# Round 8 (post hoc, prompted by a review of the paper draft): 82_review_analyses.py --vcaml, then --testbed (rebuilds
# the testbed scores from the X1 cache, about 30 min; checked against the step 2 parts), then --summary; run by hand
# after X1 step 2. Its outputs (y1_*, y2_*, y3_*) are read by 79_paper_numbers.py below.

step "R5 publication figures, S4 main LaTeX table"
"$PY" 59_figures.py
"$PY" 63_paper_table.py

step "Round 7 paper: numbers.tex from the result CSVs, paper figures, static checks of paper/main.tex"
"$PY" 79_paper_numbers.py
"$PY" 81_paper_figures.py
"$PY" 80_paper_check.py || echo "paper/main.tex: static checks failed (see above)"

step "runs.json and fold assignments"
"$PY" 53_runs_manifest.py
step "done"
