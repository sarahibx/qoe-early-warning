# Figures

Regenerate: `python 59_figures.py` (from `v2/`; also run by `reproduce_final.sh`).

| Figure | Claim it supports | Source table(s) |
|---|---|---|
| `fig1_operating_curve.pdf` | Warned share across false-alarm budgets; the model exceeds chance at every budget, and 1 FA/h cannot be resolved with the available validation time (R1, T2). | `r1_operating_curve.csv` |
| `fig2_event_study.pdf` | On average, Teams byte rate departs from normal ~6 s and inter-arrival variability ~3 s before the onset; Meet features move with the frame rate 2-4 s before (T5; averages only, not a per-onset ordering). | `event_study_b2000/event_study.csv, t5_precedence.csv` |
| `fig3_decline_start.pdf` | Most warnings precede any visible frame-rate decline: 11.1% (Meet) and 11.5% (Teams) of onsets are warned >= 3 s before the decline starts (T4). | `t4_decline_onsets.csv, t4_decline_start.csv` |
| `fig4_timelines.pdf` | What hits, misses and false alarms look like: a warned collapse, a short dip with no traffic signature, and a 'false' alarm before a freeze the onset rule ignores (T8). | `t8_error_analysis_meta.json (examples), score store` |
| `fig5_temporal_baselines.pdf` | Neither a change-point detector nor a sequence model beats the random forest (T6). | `t6_temporal_baselines.csv` |
| `fig6_transfer_calibration.pdf` | Setting the threshold from unlabelled target traffic recovers half of the transfer loss without labels; a few labelled calls overshoot the false-alarm budget (R3, T10). | `t10_transfer_labels.csv, r3_labelfree_subsets.csv, r3_labelfree.csv` |
| `fig7_adaptation.pdf` | Meet lowers frame rate and bit rate together with frame size and resolution unchanged (gradual onsets); Teams holds the frame rate, cuts bytes per frame and, in a third of onsets, resolution, until the frame rate collapses (S2). | `s2_adaptation_curves.csv, s2_adaptation_tests.csv` |
| `fig8_lead_time.pdf` | How much lead time the alarms deliver: the share of onsets warned falls steadily with the required lead; few onsets are warned more than 6 s ahead (U3). | `u3_lead_cdf.csv` |
| `fig9_guaranteed_threshold.pdf` | Guaranteed thresholds keep the per-call false-alarm rate within budget but allow pooled rates above it; realised against target rate (W1). | `w1_guaranteed.csv (72_guaranteed_threshold.py)` |
| `fig10_lead_model.pdf` | Jitter-buffer delay rises before the frame rate falls; the queue model underpredicts the lead (W3). | `w3_mmsys_drops.csv, w3_event_study.csv (73_lead_model.py)` |
| `fig11_costbenefit.pdf` | Net degraded seconds saved per hour under ASSUMED action success, savings and cost (W5). | `w5_costbenefit_grid.csv (75_operator_value.py)` |
