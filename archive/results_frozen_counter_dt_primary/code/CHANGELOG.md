# Changelog

Every change to a definition, parser, split, matching rule or metric is recorded here, with
whether it changes existing numbers. Event definition is unchanged throughout (drop >= 40% vs the
median of the last 10 non-degraded seconds, 2 consecutive 1 Hz samples, first 10 s ignored,
baseline >= 10 fps).

## 2026-10-16 (scoring correction -- changes every number produced before it)
- **`qoe_common.score_call` is now genuinely one-to-one.** The previous version was NOT one-to-one
  (I had wrongly believed and stated that it was): an onset counted as warned if any alarm fell in its
  window, one alarm could credit several onsets, and every alarm whose window held an onset was a "hit"
  so duplicate alarms were silently ignored rather than counted false. Now onsets are taken in time
  order and each takes the earliest unused alarm in [t-10, t-h]; `hit_alarms` = matched alarms; extra
  alarms in the window of an already-credited onset are reported as `dup_alarms`. Default scoring counts
  them as false (variant b); `*_ignoredup` columns give variant a. **All results from `03_baselines.py`
  and the first `05_cv_eval.py` runs used the old rule and are superseded.**
- **Degraded-period mask (`valid_mask_recover`, `episode_mask`, `detect_events_ext`)**: an episode now lasts
  from the onset until fps is back above 0.8 x the baseline at that onset (was: only the detected run
  below 0.6 x baseline). Alarms there are neither true nor false and the seconds leave the false-alarm
  denominator. `05_cv_eval.py --mask events` reproduces the old mask. Event detection is unchanged.
- **`05_cv_eval.py`**: false-alarm budgets are now 5/10/20 per hour (were 10/20/40); curves use a log
  x-axis; lead-time curve uses the matched lead of each credited onset; adds a rate-matched random
  baseline per method (random scores fired at that method's own alarm count, label-free), paired
  method-vs-method differences (`cv_<tag>_pairwise.csv`), and duplicate-alarm columns.
- **`08_lag_table.py`**: lag search over -3..+3 s (the earlier audit searched -5..+5).
- **`tests/test_scoring.py`** covers one-to-one matching, duplicates, horizon edge and the recovery mask.
- **`07_build_report.py`** builds `FINAL_REPORT.md` from `report_src/FINAL_REPORT.template.md`.
- Fixed `provenance()` reporting the string `HEAD` as the commit in a repo with no commits.

## 2026-10-16 (label spacing fix -- supersedes the mean-spacing counter labels)
- **Onset sanity check (`18_onset_sanity.py`) found artefacts in the counter labels.** They divided frames by
  the MEAN stats-sample spacing; irregular samples looked like fps drops. With the real per-sample spacing,
  Meet keeps 54 of 79 onsets (only 3 of its 27 "new" onsets survive), Teams 129 of 138, Webex 30 of 47.
  The mean-spacing results are frozen in `results_frozen_counter_meandt/` (caches renamed `*_meandt`).
- **New labels (`counter_dt`, now the default for down/up/both):** fps = frames decoded since the previous
  sample / that sample's real spacing. Spacing comes from counter/rate pairs whose rates webrtc-internals
  computes with the true timestamps (video packets, video bytes, or an audio track's packets); unknown
  spacings share the remaining time; times are rescaled to the series' start/end. Each sample lands on the
  1 Hz grid second nearest its time; a grid second with no sample is NaN (never 0 fps). Real spacing is
  known for ~99% of samples (5th-95th percentile 0.99-1.00 s). `qoe_common.sample_spacing`,
  `place_on_grid`, `place_rate_on_grid`; `tests/test_labels.py` (4 tests: jittered spacing gives a steady
  fps and no onset; mean spacing would dip; a second without a sample is NaN; unknown spacing is filled).
- **Re-audit (`17_onset_audit_corrected.py`, shift 1):** Meet 48 onsets / 38 calls, Teams 125 / 81, Webex
  27 / 21. Webex still meets the pre-set >= 20 calls-with-an-onset rule (21), so it stays in.
  Onset gallery (`19_onset_gallery.py`, 20 random onsets per app): most are clear drops or freezes;
  a minority are stuttering calls or rest on sparse samples (noted in the report).
- **Recalibrated** (`15_direction_check.py`, label rates also placed by real sample time): still +1 s for
  every app, tighter than before (Teams 92% / Webex 96% / Meet 54% of calls exactly at +1).
  `results/calibration.json`; previous one kept as `calibration_meandt.json`.
- **Primary CV rerun on these labels** (downlink, shift +1, 2 repeats; `results/cv_in_lab_*_shift1_*`,
  overwriting the mean-spacing files, which stay in the frozen folder). h = 1, valF1 F1 (95% CI):
  Meet RF 0.50 (0.39-0.60) [was 0.43], Teams RF 0.33 (0.27-0.39) [was 0.31], Webex RF 0.30 (0.21-0.39) /
  LR 0.30 (0.20-0.41) [was LR 0.34]. Recall @ 20 FA/h: Meet RF 0.58, Teams HGB 0.23, Webex LR 0.63 (27 onsets,
  CI 0.26-0.92). No app moved outside the old CI; downstream analyses held until reviewed.

## 2026-10-16 (direction and label-timing correction -- the second change to every number)
- **Frozen first.** Every result produced before this entry (traffic of both directions mixed, original
  labels) is kept unchanged in `results_frozen_combined/` (+ `FINAL_REPORT_combined.md`) and is the
  "combined" variant; `--variant combined` reproduces it (original label parser, no client identification,
  original cache `<cache>`).
- **Client identification (`qoe_common.identify_client`).** Addresses are hashed, so the client is the
  address present in the most packets; when a relay is present in nearly as many (>= 95% of the top share;
  229 Meet, 188 Teams, 28 Webex calls), the candidate with more distinct peers (client 4-5, relay 0-1).
  Flags: 2 Teams calls with the client in < 95% of packets; 0 unresolved ties. Packets not involving the
  client are dropped.
- **Direction validated (`15_direction_check.py`)** against the label's inbound video bitrate and packet
  rate (median per-call Pearson, best lag in -5..+5): bytes downlink 0.68 / 0.99 / 0.98 (Meet / Teams /
  Webex), uplink 0.37 / 0.40 / 0.18, combined 0.68 / 0.99 / 0.98 (bytes are 94-99% downlink, so combined
  ~ downlink); packets downlink 0.60 / 0.95 / 0.93, uplink 0.42 / 0.34 / 0.28, combined 0.55 / 0.94 / 0.83.
- **Label-timing bug fixed (new label definition, same onset rule).** Chrome omits `framesPerSecond` in
  some seconds (15-18% of in-lab calls have gaps), but the pipeline placed sample k at second k, so later
  labels slid earlier and the missing seconds -- typically freezes -- vanished. The corrected label is
  fps = diff(`framesDecoded`) / sample spacing, on the counter's own full 1 Hz grid (same start and length
  as the bitrate stats). On complete calls it equals `framesPerSecond` (median |difference| 0). Onsets:
  Meet 60 -> 79, Teams 69 -> 138, Webex 2 -> 47 (shift 0); `17_onset_audit_corrected.py`.
- **Calibrated alignment.** Per call, the lag maximising corr(downlink bytes in bin k, label bitrate at
  sample k+L): median and mode +1 for all three apps (Teams 79% at +1, 95% within +-1; Webex 91%, 94%;
  Meet 48%, 68%, IQR 1-2 with a tail to +5). Primary label shift S = 1 for every app
  (`results/calibration.json`, `results/label_offset_calibration.csv`). It is the counter convention: the
  sample at k+1 counts what arrived during bin k.
- **Feature variants (`--variant`, own cache each: `<cache>_down`, `<cache>_up`, `<cache>_both`,
  built by `16_build_caches.py`).** down: downlink statistics only (primary); up: the same statistics on
  uplink packets; both: downlink statistics + uplink packets/bytes + uplink/downlink byte and packet ratios.
  889 of 893 in-lab calls build (3 without a video stat, 1 with a too-short counter).
- **Webex is back in scope.** With the corrected labels it has 44 onsets in 38 calls at shift 1 (was 2), so
  it passes the >= 20-calls-with-an-onset rule; added to the CV runs.
- All scripts take `--variant` (default `down`) and `--label-shift`; `11_transfer.py` takes per-app shifts.
  Tests: 4 new (variant causality, direction split, client tie-break, shift); 15 pass.
- Outputs: `results/` = downlink (shifts 0/1/2; 1 is primary), `results/var_up`, `results/var_both`
  (shift 1), logs in `results/logs/`.
- **Rerun completed (corrected pipeline, downlink, shift 1 unless stated).** h = 1 event-F1, random forest:
  Meet 0.43 [0.33, 0.52] at 22.6 FA/h (was 0.50 in the frozen combined run), Teams 0.31 [0.26, 0.37] at 60.6
  FA/h, Webex 0.28 [0.19, 0.37] at 11.4 FA/h (logistic regression 0.34). Uplink-only is clearly worse for
  Meet/Webex, "both" ~ downlink. Shift sensitivity Meet random forest 0.54 / 0.43 / 0.32 at shifts 0 / 1 / 2.
  Also rerun: lag tables, traffic-rule diagnostic (now incl. Webex), precursors (incl. Webex),
  feature importance, estimator baseline (incl. Webex), transfer, profile decoding (`--variant both`),
  alternative-label audit (counter fps). Not rerun: recovery-tail sensitivity, event sweep, RTP comparison.
- `07_build_report.py`: new placeholders `dircheck`, `calib`, `onsetaudit`, `variants`; leadcdf uses the
  calibrated shift; audit/duration/sweep fall back to `results_frozen_combined/` (original labels).
- `13_alt_labels.py --fps-source counter|series` (default counter); `12_decode_profiles.py --variant`;
  `14_traffic_rule_diag.py` includes Webex. Report template rewritten for the corrected pipeline (old
  template in `results_frozen_combined/`).

## 2026-10-16 (follow-up list: diagnostics, new experiments, corrections)
- **Found: packet direction was never detected.** IP addresses in all packet CSVs are hashed, so
  `load_packets` found no private client address; `direction` = "unknown" for all 3,816 loaded calls and
  every UDP packet was counted as downlink (uplink features identically zero). No code changed yet; all
  report wording changed from "downlink" to "both directions combined". Numbers unchanged. A
  downlink-only rerun (client = the hashed address present in ~99% of packets) is an open decision.
- **Traffic-rule diagnostic (`14_traffic_rule_diag.py`)**: scores are not tied at the top (3,356 distinct
  values in Meet, none at 1), so per the instruction the score was **not** changed. Meet's largest byte-rate
  drops are in calls without onsets.
- **`08_lag_table.py --name`** added; +-10 s lag search written to `results/lag_table_pm10.csv`.
- **`04_precursors.py`**: controls are drawn from all calls of the app, matched on time since call start
  (+-2 s), up to 5 per event window, without replacement; event and control windows now use the recovery
  mask (`valid_mask_recover`), so Teams has 45 event windows (was 46). Meet controls 9 -> 90, Teams 137 -> 220.
  Figure title changed to "all UDP packets, both directions". Writes `precursors_<app>_means.csv`.
- **`05_cv_eval.py --drop-tail-onsets`** (sensitivity, tag suffix `_droptail`): removes onsets that start
  inside the previous episode's recovery tail and masks [t-10, t-1] before each. Default off; main
  numbers unchanged.
- New scripts, all reusing 05's folds/threshold/scoring via `cv_helpers.py`: `09_feature_importance.py`,
  `10_estimator_baseline.py`, `11_transfer.py`, `12_decode_profiles.py`, `13_alt_labels.py`.
- `07_build_report.py`: new generated tables (lag10, tcdiag, droptail, estimator, featimp, transfer,
  altlabels, profiles, impsplit).
- Report: section 8 "Additional experiments" added; precursors, corrections, limitations and reproducing
  renumbered to 9-12. Added the reason for rotating folds (section 6) and a clearly labelled external
  preliminary finding (24 Microsoft sample calls) supplied by the author and not reproduced here.

## 2026-10-16 (rerun under corrected scoring)
- Reran Meet and Teams, shifts 0/1/2 (2 repeats, 1000 bootstraps) and two single-repeat attribution runs
  (`results/ablation_maskevents`, `--mask events`). Regenerated `tables_cv.md`, `lag_table.csv` and
  `FINAL_REPORT.md`; all prose numbers in the report were rewritten from the new tables.
- Effect on headline numbers: Meet random forest h = 1 F1 0.69 -> 0.56 (one-to-one matching, old mask)
  -> 0.50 (0.8x recovery mask). Meet gradient boosting is 0.54; Teams is a tie at 0.22-0.25.
- 13 of 60 Meet and 8 of 69 Teams onsets begin inside the previous episode's recovery tail (kept).

## 2026-10-16 (earlier)
- **Added `05_cv_eval.py --label-shift S`**: label at second t becomes original fps at t+S
  (labels moved S s earlier relative to the packets). Default 0 = no change to existing numbers.
  Output files get a `_shiftS` suffix.
- **Fixed `--label-shift` for calls shorter than the shift** (a Teams call with 1 labelled second
  made the shifted label array longer than the feature array and crashed the run). Shifted array
  now keeps the original length. Shift runs 0/1/2 for Meet and Teams (2 repeats each) then completed;
  shift-0 numbers are identical to the earlier 3-repeat run (same folds, headline = repeat 0).
- **Added `06_make_tables.py`**: report tables are generated into `results/tables_cv.md` from the saved
  CSVs instead of being typed by hand (ground rule 5). `FINAL_REPORT.md` tables predate this and
  are still hand-transcribed.
- **Added `qoe_common.provenance()` and `results/cv_<tag>_meta.json`**: git commit (or
  `no-commit`), dirty flag, library versions, code constants, argv, seeds, horizons, threshold rule.
  No effect on numbers.
- **Added `tests/test_causal.py`** (ground rule 1). Features at second s are unchanged when all
  packets after second s are replaced; a deliberately leaky feature fails the same check.
  All pass. Run: `python -m unittest discover -s tests -v`.
- **`git init`** (no commit yet) and `.gitignore` (data, caches, and the unrelated grading files).

## 2026-10-15/16 (earlier today)
- **`05_cv_eval.py` added**: grouped 5-fold CV, pooled test onsets, call-level bootstrap CIs (1000
  resamples, same resampling indices for every method), recall vs false-alarms/h curves,
  cumulative lead-time curve, models: logistic regression, random forest, gradient boosting,
  traffic-change rule, random scores. Folds: test = fold k, validation = fold k+1, train = rest.
  Threshold rules: `valF1` (max event-F1 on validation, ties -> fewer false alarms) and
  `fa10/20/40` (largest validation recall subject to the false-alarm budget). **Changes the
  reported numbers** relative to the five random 60/20/20 splits of `03_baselines.py`.
- **Fixed fold builder bug in `05_cv_eval.py`**: event-free groups were assigned by (onsets, size)
  so one fold absorbed all of them (Teams folds were 9/11/11/11/249 calls). Now balanced by call
  count; script prints fold sizes and stops if the largest fold is > 1.5x the smallest.
  The first Teams run was invalid and was discarded and rerun. Meet folds were identical under both
  versions (all folds tied at 12 onsets), so Meet results did not change.
- **`04_precursors.py --dataset`** filter added (in-lab only). Precursor plots rerun in-lab only.

## 2026-10-05
- **`qoe_common.py::_labels_from_webrtc_json`**: match inbound video stats by the series'
  `statsType == "inbound-rtp"` instead of the substring "inbound" in the key name (found 0 stats on
  all 4554 real calls before). Sample times are now interpolated between each series' own
  `startTime`/`endTime` instead of assuming exactly 1 Hz. Changes numbers (nothing loaded before).
- **`qoe_common.py::best_lag`**: lengths clamped and lags >= call length skipped; Python
  negative-slice behaviour crashed 15 short calls. Affects only the lag diagnostic and 15 calls
  that previously failed to load.
- **`00_make_manifest.py`**: `net_csv`/`label_path` written as absolute paths (data now lives in
  `Downloads\vcaml_data`, outside the repo). No effect on numbers.
- Data and feature cache moved out of the OneDrive-synced folder (`Downloads\vcaml_data`,
  `Downloads\vcaml_cache`); pass `--cache` explicitly.
