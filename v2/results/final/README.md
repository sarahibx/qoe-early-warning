# Final-report results

Regenerate everything (from `v2/`): `QOE_CACHE=<cache dir> PY=<python> bash reproduce_final.sh`.
Plans: `docs/FINAL_EXPERIMENTS_PROTOCOL.md`; write-up: `docs/FINAL_EXPERIMENTS_RESULTS.md`.
Provenance: `runs.json` (commit, seeds, settings, wall-clock time per run); fold assignments: `folds.csv`.

| Task | Tables | Figures | Script |
|---|---|---|---|
| score store (used by T2-T4, T6, T8) | `scores/*.pkl` (not in git), `scores/timings.csv` | | `42_score_store.py` |
| T1 cluster bootstrap | `t1_cluster_bootstrap.csv` | | `43_cluster_bootstrap.py` |
| T2 operating curve | `t2_operating_curve.csv`, `t2_operating_curve_diffs.csv` | `t2_operating_curve_{meet,teams}.png` | `44_operating_curve.py` |
| T3 negative controls | `t3_negative_controls.csv` | | `45_negative_controls.py` |
| T4 decline start | `t4_decline_start.csv`, `t4_decline_summary.csv`, `t4_decline_onsets.csv` | | `46_decline_start.py` |
| T5 precedence | `t5_precedence.csv`, `t5_precedence_onsets.csv`, `event_study_b2000/event_study.csv` | `event_study_b2000/event_study.png` | `47_precedence.py`, `39_event_study.py` |
| T6 temporal baselines | `t6_temporal_baselines.csv` | | `48_temporal_baselines.py` |
| T7 model families | `t7_model_families.csv`, `t7_model_settings.csv` | | `49_model_families.py` |
| T8 error analysis | `t8_onset_groups.csv`, `t8_onsets.csv`, `t8_false_alarms.csv`, `t8_false_alarm_summary.csv`, `t8_fa_followup_posthoc.csv` | `t8_example_{warned,missed,false_alarm}.png` | `50_error_analysis.py`, `51_fa_followup.py` |
| T9 stratification | `t9_stratification/onset_predictability*.csv` | | `35_onset_predictability.py` |
| T10 transfer labels | `t10_transfer_labels.csv`, `t10_transfer_reference.csv` | `t10_transfer_labels.png` | `52_transfer_labels.py` |
| R1 low budgets | `r1_operating_curve.csv`, `r1_operating_curve_diffs.csv`, `r1_validation_hours.csv` | fig1 | `54_low_budget.py` |
| R2 MMSys 2024 observation limit | `r2_mmsys/r2_mmsys_{drops,summary,sample}.csv`, `r2_mmsys/r2_mmsys_meta.json` | | `58_mmsys_observation_limit.py`, `remote_zip.py` |
| R3 label-free calibration | `r3_labelfree.csv`, `r3_labelfree_subsets.csv`, `r3/*.pkl` | fig6 | `57_labelfree_calibration.py` |
| R4 history length | `r4_history_length.csv` | | `56_history_length.py` |
| R7 baseline floor | `r7_baseline_floor.csv` | | `55_baseline_floor.py` |
| R5 publication figures | | `figures/fig1-fig11.{pdf,png}`, `figures/FIGURES.md` | `59_figures.py` |
| S1 receiver-statistics observer | `s1_receiver_stats.csv`, `s1/*.pkl` (not in git) | | `60_receiver_stats.py`, `receiver_stats.py` |
| S2 adaptation around onsets | `s2_adaptation_tests.csv`, `s2_adaptation_curves.csv`, `s2_adaptation_onsets.csv` | fig7 | `61_adaptation_event_study.py` |
| S3 label-free calibration within an application | `s3_labelfree_inapp.csv`, `s3_labelfree_inapp_subsets.csv`, `s3/*.pkl` (not in git) | | `62_labelfree_inapp.py` |
| S4 main table | `paper/table_main.tex` | | `63_paper_table.py` |
| U1 operator-realistic visibility | `u1_visibility.csv`, `u1/*.pkl` (not in git) | | `64_visibility.py` |
| U2 RTP equivalence (TOST) | `u2_rtp_equivalence.csv` | | `65_rtp_equivalence.py` |
| U3 operator view | `u3_operator_view.csv`, `u3_lead_cdf.csv`, `u3_onsets.csv` | fig8 | `66_operator_view.py` |
| U4 shift within an application | `u4_shift.csv`, `u4/*.pkl` (not in git) | | `67_throughput_shift.py` |
| U5 processing cost (machine-dependent) | `u5_processing_cost.csv` | | `68_processing_cost.py` |
| U6b real-world alarm rate (descriptive) | `u6b_realworld_alarms.csv` | | `70_realworld_alarms.py` (needs the real-world archive) |
| V1 relative features | `v1_{inapp,cross,u4,realworld}.csv`, `v1_*_auc.csv` | | `76_relative_features.py` (realworld needs the U6b cache) |
| W1 guaranteed thresholds | `w1_guaranteed.csv`, `w1_monotonicity.csv`, `w1_sample_size.csv`, `w1_folds.csv` | fig9 | `72_guaranteed_threshold.py` |
| W2 unlabelled adaptation | `w2_{cross,u4,realworld}.csv`, `w2_*_diagnostics.csv` | | `74_unlabelled_adaptation.py` (realworld needs the U6b cache) |
| W3 queue model of the lead | `w3_predictions.csv`, `w3_mmsys_drops.csv`, `w3_vcaml_onsets.csv`, `w3_event_study.csv` | fig10 | `73_lead_model.py` (model: `docs/W3_LEAD_MODEL.md`) |
| W4 benchmark | `benchmark/reference/results.csv`, `benchmark/reference/acceptance.csv` | | `benchmark/` |
| W5 operator view | `w5_costbenefit_inputs.csv`, `w5_costbenefit_grid.csv`, `w5_alarm_reasons.csv`, `w5_reason_summary.csv`, `w5_reason_stability.csv` | fig11, fig4 (reasons) | `75_operator_value.py` |
| W6 public dataset search | `w6_dataset_samples.json` | | `71_dataset_samples.py` (reads remote archives) |
| X1 step 1, real-network Teams feasibility (no model) | `x1_testbed/x1_{sample,calls,onsets,summary,features,diagnostics}.csv`, `x1_meta.json` | | `77_testbed_feasibility.py --run`, `--diagnose` (reads 1,500 remote calls; per-second cache not in git) |
| X1 step 2, early warning on real-network Teams calls | `x1_testbed/x1_step2_{lag,lag_calls,decline}.csv`, `x1_step2.csv`, `x1_step2_meta.json` | | `78_testbed_warning.py --lag`, `--run`, `--summary` (needs the X1 per-second cache; per-fold parts not in git) |
| Round 7 paper numbers and checks | `../../../paper/numbers.tex`, `../../../paper/numbers_check.csv` | | `79_paper_numbers.py`, `80_paper_check.py` |
| Round 8 (post hoc, prompted by a review of the draft): Y1 matched realised rates, Y2 alarm accounting, Y3 call age | `y1_matched_rate.csv`, `y1_matched_rate_diffs.csv`, `y2_alarm_accounting.csv`, `y3_call_age.csv`, `y3_call_age_budget.csv`, `y_review_meta.json`, `y_testbed_log.txt`, `y_summary_log.txt`; call-age scores in `y3/` | | `82_review_analyses.py --vcaml`, `--testbed` (needs the X1 cache; rebuilt testbed scores not in git), `--summary` |
| Round 9 (post hoc, prompted by further reviews): Z1 zero-alarm threshold rule and fallback audit, Z2 call age kept with traffic swapped, Z3 testbed block size, Z4 detect the present then alarm | `z1_fallback_audit.csv`, `z1_zero_alarm.csv`, `z1_testbed_threshold_check.csv`, `z2_swap.csv`, `z3_block_size.csv`, `z4_nowcast.csv`, `z_onset_ages.csv`, `z_review2_meta.json`, `z_rebuild_log.txt`, `z_nowcast_log.txt`; refits in `z1/` (not in git) | | `83_review2_analyses.py --t6`, `--testbed` (needs the X1 cache), `--nowcast`, `--summary` |
| U6 real-world feasibility (no model) | `u6_realworld_feasibility.csv`, `u6_realworld_summary.csv` | | `69_realworld_feasibility.py` (needs the real-world archive, not in `reproduce_final.sh`) |

## Protocol changes

| Change | Status |
|---|---|
| T1-T10 analysis plans | pre-registered (commits 98020e0, e0d70bf, c620cef, 42c9d3f) |
| Profile-level bootstrap with B = 2000 from T1 onward | pre-registered |
| T1 coarser clusters (similar throughput, recording order) | pre-registered |
| T3 test-time onset permutation and half-length circular shift | post hoc (5ecb9ab): the registered time shift is invalid for Meet (calls 37-38 s) |
| T8 follow-up of false alarms by uncounted frame-rate drops | post hoc, after viewing the example timelines |
| T9 categorical impairment types | not available in vcaml (confirmed from the paper); stratified by continuous profile parameters instead, as registered |
| T11 second-dataset check | not run in Batch 5; run as R2 on the public data with a new analysis |
| Round 2 plans R1-R7 | pre-registered (51dc813) |
| R2 field mapping, 180 ms persistence, placebo noise floor | pre-registered (7895817), before any drop was analysed |
| R2 600-call random sample instead of the full 8 GB download | pre-registered deviation (5d19253): link too slow for the full download |
| R2 lead of delay over quality, first-drop-per-call sensitivity | post hoc, descriptive |
| R6 deterministic SSRC order in the RTP features (377e1e7) | fix found by the clean-checkout reproduction; Teams RTP logistic-regression outputs regenerated |
| Round 3 plans S1-S4 | pre-registered (d2a4082) |
| S2 mechanism (Meet frame-rate adaptation, Teams frame-size and resolution adaptation); fig7 resolution-share panel | post hoc, descriptive |
| Round 4 plans U1-U6 | pre-registered (58b07cc) |
| U6b real-world alarm rate | registered after the feasibility report, before running (db38e80); feature-distribution diagnostic post hoc |
| U3 truncation flag also set when an episode ends at a missing label (not only at the call end) | clarification during the run: the last labelled second is missing in every call (label shift), so episodes never reach the call end |
| U5 streaming-row check: one row differs (first packet after silence lacks its predecessor outside the window) | found during the run; timing unaffected |
| V1 plan (Round 5 item, run alone) | pre-registered (337cb4c) |
| Round 6 plans W1-W6 | pre-registered (f09f86b W6; 1820fb1 W1, W3 with the model and predictions; ec54a7a W2, W5; 7432d5d W4) |
| W1 transfer refit compared with R3 to 1e-9 (thread-order summation in the forest changes the last bit) | found during the run |
| W5 mean warned episode length pooled over draws with NaN draws skipped (a draw without a warned onset at 1-2 FA/h) | found during the run |
| X1 step 1 plan | pre-registered (27b8020); sample list committed before any label was read (4608169) |
| X1 summary rebuilt from the saved per-call files after a column-name error; no call re-read, no rule changed | found during the run |
| X1 diagnostics (missing-second positions, quality scale, onset concentration) | post hoc, descriptive |
| X1 step 2 plan | pre-registered (3fe3b42); label lag (0 s) committed before any model (d5889d6) |
| X1 step 2 meta file: bootstrap description corrected to the block bootstrap used; summary rebuilt, no number changed | found during the write-up |
| Round 8 plans Y1-Y3 | post hoc (after all other results; prompted by a review of the draft), registered before running (b0a5cfa) |
| Y1 also evaluates the call-age model of Y3: in the script before any result, but not among the registered Y1 methods | deviation, reported |
| Y3 "thinned" call age (calls kept at random to meet 10 FA/h): added after the Y3 result showed no call-age threshold meets the budget | post hoc |
| Y3 budget flags (`y3_call_age_budget.csv`, `--age-budget`): call-age models refitted to save them; scores differ from the first fit by at most 8e-16 (parallel tree summation), no alarm differs (2,940 test calls checked). Scoring calls one at a time instead of in one batch splits ties between calls of the same age and must not be used for this check | found during the write-up |
| Round 9 plans Z1-Z3 | post hoc (prompted by a second review), registered before running (6bb3529; preamble wording fixed before running, 16cc400) |
| Round 9 plan Z4 (detect the present, then alarm) | post hoc (prompted by a third review), registered before running (f13fb09; that commit also carried an unrelated Table I layout edit of the paper) |
| Paper: the no-alarm threshold rule is reported as a post hoc deviation next to the registered rule; every comparison keeps the registered rule | 2026-11-24 |
| Analysis environment reinstalled from `requirements.txt` (temporary-folder cleanup removed its files); all earlier figures regenerate byte for byte | 2026-11-20 |
| Home directories written as `~` in all provenance files | release preparation; tracked files rewritten by `scrub_paths.py` (paths only) |

Main-protocol deviations (before these experiments) are listed in `PROTOCOL_V2.md`, section "Deviations".
