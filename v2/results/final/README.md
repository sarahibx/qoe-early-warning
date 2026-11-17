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

## Protocol changes

| Change | Status |
|---|---|
| T1-T10 analysis plans | pre-registered (commits 98020e0, e0d70bf, c620cef, 42c9d3f) |
| Profile-level bootstrap with B = 2000 from T1 onward | pre-registered |
| T1 coarser clusters (similar throughput, recording order) | pre-registered |
| T3 test-time onset permutation and half-length circular shift | post hoc (5ecb9ab): the registered time shift is invalid for Meet (calls 37-38 s) |
| T8 follow-up of false alarms by uncounted frame-rate drops | post hoc, after viewing the example timelines |
| T9 categorical impairment types | not available in vcaml (confirmed from the paper); stratified by continuous profile parameters instead, as registered |
| T11 second-dataset check | not run: data and earlier analysis not in this repository |

Main-protocol deviations (before these experiments) are listed in `PROTOCOL_V2.md`, section "Deviations".
