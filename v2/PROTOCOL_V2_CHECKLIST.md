# Protocol v2 checklist: what the code does (task 7, 2026-10-21)

**I could not find the Protocol v2 document with the [confirm] boxes.** It is not in `project_code/`, `qoe_project/`, Downloads or any earlier task message. So I could not edit its wording or compare it line by line. Instead, each item below states what the v2 code does, with the file and function, so the text can be checked against it.

- **[x]** means the code fact is written down here.
- **⚑** marks behaviour a protocol text could easily state differently, where a difference would matter.
- No code was changed for this checklist.

Paths are relative to `v2/`.

## [x] Data checksums and package versions

- **Checksums: none in the pipeline.** No script computes or verifies a data checksum. `../manifest.csv` holds only paths (`call_id, dataset, app, group, net_csv, label_path`).
- **Recorded now, as a record only:** the SHA-256 of every file in the manifest is in `results/data_checksums.csv`, and the release zips in Downloads are in `results/data_checksums_archives.csv` (`scratch/data_checksums.py`).
- **Versions in run metadata:** every `*_meta.json` comes from `qoe_common.provenance`. It records argv, Python, numpy, pandas and scikit-learn versions, `COOLDOWN_S`, `LEAD_MAX_S`, `BURST_GAP_S` and the event definition.
- **⚑ Code version:** `git_commit` is `no-commit` and `git_dirty` is always true, because the project is not under git. No code checksum is recorded either, so the meta files cannot identify the code version.
- **Versions used on this machine:** Python 3.13.5, numpy 2.3.3, pandas 2.3.3, scikit-learn 1.9.1, matplotlib 3.10.9, scipy 1.18.1 (via scikit-learn), joblib 1.5.2. Windows 11, Intel i7-12650H, 16 logical CPUs.

## [x] The list of IP/UDP columns

`qoe_common.second_features` and `add_context`, `--variant down`. There are **32 model inputs**.

**Row s** covers the downlink UDP packets (destination = the identified client, source not the client) with arrival time in [t0+s, t0+s+1).

**12 base columns:**
- `pkts`, `bytes` (sum of `udp.length`);
- `len_mean`, `len_std`, `len_min`, `len_max`, `len_med`;
- `iat_mean`, `iat_std`, `iat_max` (gaps between consecutive downlink packets ending in row s);
- `bursts` (packets whose gap is > 5 ms);
- `silent` (no downlink packet in row s).

**20 context columns:** `rel10`, `m3`, `m5`, `std5` and `slope5` of each of `pkts`, `bytes`, `bursts` and `iat_mean`.
- `rel10` = x[s] / median(x[s−10..s−1]), with at least 3 values, else 1.0.
- `m3` / `m5` = mean over the last 3 / 5 s.
- `std5` = standard deviation over the last 5 s, with at least 2 values.
- `slope5` = (x[s] − x[s−4]) / 4.

**Other rules:**
- NaN and ±inf become 0.
- `cv_helpers.load_base` drops every `rtp_*` column from the model inputs.
- Definitions of all 32 columns are in `FEATURE_DICTIONARY.md`.

## [x] Baseline lookback limit

`qoe_common.detect_events_ext`, `EventDef`: `base_win` 10, `base_min` 5, `min_base_fps` 10, `startup` 10.

- **Baseline at second t:** the median of the last 10 labelled seconds since startup that were not flagged. At least 5 are needed; below that there is no baseline and no flag.
- **No events** while the baseline is under 10 fps.
- **Flag:** fps ≤ 0.6 × baseline. A flagged second never enters the baseline, even if its run is shorter than the 2 s needed for an onset.
- **⚑ The lookback has no time limit.** It counts seconds, not a fixed span: after a long episode or a run of missing labels, the baseline reaches back before it.
- **Feature lookback, separately:** at most 11 rows (`rel10`: s−10..s). The `iat_*` and `bursts` gaps reach back to the previous packet. RTP sequence, jitter and stream-choice state run from call start.

## [x] Missing-sample rule

`qoe_common.sample_spacing`, `place_on_grid`. The same rules apply to the received label (`framesReceived`) and the decoded label.

- **Sample spacing:** each stats sample's real spacing comes from a counter and its rate, tried in this order: video packets, video bytes, then audio packets of the same connection.
- **Implausible spacing:** a spacing outside 0.2–5 s is unknown.
- **Unknown spacings:** they share the remaining time equally. If that leaves under 0.2 s each, they get the mean spacing instead. All spacings are then rescaled to the series' start and end times.
- **Placement:** each sample goes to the nearest grid second. Two samples in one second are pooled (frames / time).
- **Gaps:** a grid second with no sample is **NaN, never 0 fps**. A counter decrease is NaN.

**Effect of a NaN label second:**
- it is skipped by the baseline;
- it breaks the 2 s persistence;
- it is not monitored for false alarms.

## [x] Recovery baseline

`qoe_common.episode_mask`, `valid_mask_recover`; `RECOVER_FRAC` = 0.8.

- **Episode length:** an episode is masked from its onset at least to the end of its detected run. It then continues while fps ≤ 0.8 × the baseline **frozen at the onset second**.
- **Masked seconds:** the first 10 s, seconds with no label, and episodes.
- **Alarms in masked seconds:**
  - they may still be matched to an onset;
  - an unmatched one counts as `deg_alarms`, not false.
- **False-alarm rates:** `fa_per_hour` excludes masked hours; `fa_per_hour_strict` counts every unmatched alarm over every monitored hour.
- **⚑ A missing label ends the extension.** If fps is still low after the gap, those later seconds are monitored, so alarms there count as false.

## [x] Traffic-rule formula

`05_cv_eval.run_repeat`, method `traffic_change`.

- **Score:** `clip(1 − bytes_rel10[s], 0, 1)`, where `bytes_rel10[s]` = bytes[s] / (median(bytes[s−10..s−1]) + 1e−9). The median needs at least 3 of those 10 seconds; without it the score is 0.
- **Thresholds:** no training. Thresholds are chosen on validation exactly as for the learned models (valF1, and the fa5 / fa10 / fa20 budgets).

## [x] Estimate-then-threshold rule

`10_estimator_baseline.py`.

**Regressor:**
- `HistGradientBoostingRegressor(max_iter=200, learning_rate=0.1, random_state=0)`.
- Trained on every labelled second ≥ 10 of the training calls, degraded seconds included.
- Inputs: the same 32 columns at row s. Target: the label at s (shift +1).
- The estimate is clipped at 0.

**Onset logic on the estimate:** the label's logic with persistence 1 (drop ≥ 40%, baseline = median of the last 10 non-flagged estimates, at least 5 needed, ≥ 10 fps, startup 10).

**Two ways to alarm:**
- `estimator_rule`: an alarm on every flagged second, through the same alarm policy (5 s cooldown); nothing is tuned.
- `estimator_score`: score = 1 − estimate / baseline (0 without a baseline), with the threshold chosen by valF1 on validation (plus fa20).

## [x] Hyperparameters

All fixed in code; **none is tuned**.

**Models:**
- `logreg`: StandardScaler, then `LogisticRegression(class_weight="balanced", max_iter=2000)`; other settings default (L2, C = 1, lbfgs).
- `random_forest`: `RandomForestClassifier(n_estimators=200, min_samples_leaf=5, class_weight="balanced_subsample", n_jobs=-1, random_state=0)`.
- `hgb`: `HistGradientBoostingClassifier(max_iter=150, learning_rate=0.1, class_weight="balanced", early_stopping=False, random_state=0)`.
- Training rows: the unmasked seconds of the training calls. Targets use the corrected window (s+h+1 ≤ t ≤ s+11).

The same model definitions are used in 05, 09, 10, 11 and 20.

**Alarms and thresholds:**
- Cooldown 5 s; monitoring starts at 10 s.
- **valF1 threshold** (`qoe_common.pick_threshold`):
  - candidates: 60 quantiles (q = 0.5 to 0.999) of the validation scores in unmasked seconds;
  - choice: the highest event-F1, ties broken by fewer false alarms per hour;
  - if F1 is 0 everywhere, the 0.99 quantile.
- **Budget thresholds fa5 / fa10 / fa20** (`05.cands`, `budget_thr`):
  - candidates: 70 quantiles (50 from 0.5 to 0.99, 20 from 0.991 to 0.9995);
  - choice: the highest validation recall with false alarms per hour ≤ the budget, ties broken by fewer false alarms;
  - if none fits, the highest candidate.

**Folds and controls:**
- 5 folds of impairment-profile groups: validation = fold k+1, training = the other 3.
- The `vr_` control is averaged over 100 seeds.
- 1,000 bootstrap resamples.
- Corrected window `wmax` = 10; processing time 0.083 s.

## [x] Seeds

**Folds and the random baseline:** `default_rng(2000 + r)` for draw r. The fold shuffle comes first, then one random score per second per call.

**Random control `vr_`:** `default_rng([2000 + r, k, h, j])`, j = 0..99.

**Models:** `random_state=0`.

**Bootstrap:** `default_rng(12345)`.
- Group-level in 05 (`boot_weights`).
- Call-level in 10, 11, 20 and 21 (`boot_idx`; no groups).
- These are identical here, because every profile group holds one call in all three apps.

**Other scripts:**
- 09 permutations: `default_rng(7 + r)`.
- 19 onset gallery: 42.
