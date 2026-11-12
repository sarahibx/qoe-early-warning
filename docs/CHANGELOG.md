# Changelog

Every change to a definition, parser, split, matching rule or metric is recorded here, with
whether it changes existing numbers. Event definition is unchanged throughout (drop >= 40% vs the
median of the last 10 non-degraded seconds, 2 consecutive 1 Hz samples, first 10 s ignored,
baseline >= 10 fps).

## 2026-11-12 (v2: protocol frozen; RTP setting, telemetry baselines, five-draw combine; environment pinned)
- **Protocol v2 frozen** in `v2/PROTOCOL_V2.md`, git tag `protocol-v2-frozen`, before any RTP model was trained.
- **`05_cv_eval.py`**: accepts `--setting rtp` (the only model script that does); `--call-set rtp_eligible` restricts
  a run to `results/rtp/rtp_calls.csv` (forced under rtp, checked against the cache's own eligibility); new methods
  `telemetry_rf` (privileged: received-fps history up to row s - 1) and `telemetry_rf_d0` (deviation 1: no delay);
  `--draw r` runs one fold draw and saves its per-call results (`cv_<tag>_parts.pkl`). Existing methods' numbers are
  unchanged: the IP/UDP pilot equals the reproduction run on every shared row.
- **`29_combine_settings.py`** (new): five-draw means, ranges and CIs per setting, and the paired differences of the
  protocol's hypotheses (RTP - IP/UDP, model - traffic rule, model - random control, model - telemetry).
- **Environment pinned** (`requirements.txt`: Python 3.13, numpy 2.3.3, pandas 2.3.3, scikit-learn 1.9.1, scipy
  1.18.1, joblib 1.5.2, matplotlib 3.10.9). Under pandas 3.1 one Webex call
  (`...webex-chrome-28_17_470_123_0_45_234-1684216955`) fails to build, changing the call set. With the pins a new
  machine builds 889 calls with the author's 4 failures and reproduces the saved draw-0 Meet dry run exactly
  (`v2/scratch/repro`: 7 of 7 tables, 4 byte-identical, 3 within 1e-9).
- **Run 0 (pilot)** in `v2/scratch/pilot/`: Meet, h = 1, draw 0, both settings on the same 299 calls and folds;
  setting-independent methods are identical across settings. Scratch, not results.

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
  The mean-spacing results are frozen in `archive/results_frozen_counter_meandt/` (caches renamed `*_meandt`).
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
- **Frozen (stage 4):** `archive/results_frozen_counter_dt_primary/` holds these primary-CV outputs, the
  recalibration, re-audit and gallery, logs, and an exact copy of all code, tests, template and manifest
  (`code/`), with `SHA256SUMS`. Checked that every older file in `results/` is identical to its copy in
  `archive/results_frozen_counter_meandt/`. New `TIMELINE.md`: ordered overview of stages 0-5 with headline
  numbers and where each is kept. Downstream reruns (stage 5) overwrite the stale stage-3 files in `results/`.

## 2026-10-21 (v2, task 7: rate-based jump rule, rtp_no_video, protocol checklist, draw-0 dry run; no RTP model)
- **Jump rule (`rtp_features.seq_events`):** a forward step d > 100 on one SSRC that is not an RFC restart is a
  discontinuity when d > 2 x r x g (g = arrival gap since that SSRC's previous packet; r = its packets in the 5 s
  before the gap, ending at the previous packet, / 5). It is handled like a restart (new epoch, no loss, pending
  gaps dropped) and counted in `rtp_restarts`. The 3000 / 100 RFC rule is unchanged and takes precedence.
  Constants `JUMP_MIN_STEP`, `JUMP_RATE_FACTOR`, `JUMP_RATE_WINDOW_S`. The window is taken before the gap: a window
  ending at the jump packet overlaps the gap and reads 0 after any outage >= 5 s (both readings give the same
  result on every jump checked).
- **Counted losses (eligible calls, task 6 -> now):** Meet 1,862 -> 986, Teams 12,021 -> 7,440, Webex 203,880 ->
  1,080. All 86 Webex jumps of 1001-3000 are discontinuities (gap 0.009-0.18 s; the stream could have sent <= 4.3
  packets). Restarts Meet 0 -> 2, Teams 0 -> 26, Webex 67 -> 214. **Not changed, flagged:** 285 Webex
  discontinuities (14 calls) are pairs -- a re-sent old number > 100 back triggers the RFC backward restart and the
  next normal packet the rate rule; RFC 3550 A.1 probation would avoid this (`scratch/pingpong_check.py`).
- **`rtp_no_video`:** new 0/1 column, 1 on rows with no video stream yet (causal selection); every RTP feature of
  such a row is 0 (was NaN, then 0 in the model matrix). No context transforms. 143 Webex rows after startup; 0 on
  Meet / Teams. Dictionary 101 -> 102 rows.
- **Tests (v2):** 85 pass. New: 2000-number jump after 0.05 s at 100 pkt/s = discontinuity; 20-number jump after
  0.5 s = 19 losses; a jump the stream could have sent stays loss; RFC restart takes precedence; no-video rows.
  Two task-6 tests now give the stream a 100 pkt/s history so that the rate rule does not fire.
- **`v2/22_combine_draws.py --root`** (default `results`): needed to combine a dry run outside `results/`. Same
  numbers.
- **Protocol checklist:** `v2/PROTOCOL_V2_CHECKLIST.md` states what the code does for each [confirm] item; the
  Protocol v2 document itself was not found. Data checksums (SHA-256 of every manifest file and the release zips)
  recorded in `v2/results/data_checksums*.csv`; the pipeline itself computes none. No code changed for it.
- RTP cache rebuilt (`<cache>_down_recv_rtp`; task-6 build kept as `_rtp_task6`). Snapshots:
  `results/rtp/*_before_jump_rule.*`.
- **Dry run (scratch, `v2/scratch/dryrun/`):** draw 0, IP/UDP, all apps, h = 1/3/5, every model and control (05,
  20, 21 + combine, 10, 11, 09, 22, 06): 17/17 steps exit 0 in 1 h 54 min; the scratch grid's received + corrected
  cell is reproduced exactly (39/39 CSVs, every grid row, identical numbers). Five-draw estimate on this laptop,
  sequential: IP/UDP ~7.8 h; RTP setting ~12-20 h (model fits 1.9-2.7x slower at the RTP width, measured on noise
  padding, no RTP feature used). No number from it is a result. Note: `v2/FINDINGS_TASK7.md`.
- **`PROJECT_STORY_SIMPLE.md`** (new, no number changed): the whole project from day 0 in plain English -- what it is
  about, background, what it adds to earlier work (vcaml etc.; literature statements flagged "check before you
  submit"), where it stands, the step-by-step story, open decisions, limits.

## 2026-10-21 (v2, task 6: label settled, RTP restart rule, causal stream choice, caches rebuilt; no model)
- **Label vs stream (`v2/28_label_track_check.py`):** on the 24 eligible calls whose RTP frames completed are >= 1.5x
  the received label (25 before the rebuild below), the label track's SSRC is the packets' video SSRC in 24/24 and
  no other inbound video track receives a single frame: **0 track switches**. The label is unchanged (no onset
  count, calibration or Webex-rule change); the 16 onsets in these calls (Teams 11, Webex 5) are marked "label
  and network disagree" in `v2/results/onsets_label_network_disagree.csv` for the error analysis.
- **RFC 3550 restart rule (`rtp_features.seq_events`):** a forward step > 3000 or a backward step > 100 on one
  SSRC resets its sequence state; the jump counts no loss and pending gaps are dropped. New feature
  `rtp_restarts` (+ transforms; dictionary 96 -> 101 rows). Webex counted losses 224,663 -> 203,880: 86 Webex
  calls have one jump of 1001-3000 numbers (195,215 skipped), below the threshold, so they still count.
- **Causal stream choice (`rtp_features.causal_selection`):** valid SSRCs and the video payload type are decided
  per row from the packets seen so far (same rules); the whole-call choice is kept only for eligibility (a
  study-inclusion rule) and the agreement report. Same video stream as the whole-call choice on 96.3% / 99.8% /
  93.4% of rows after startup (Meet / Teams / Webex). Causality test now re-derives the selection.
- **Fix found while checking the restart rule:** sequence state is now per SSRC over all its payload types (Meet
  sends PT 99 and 46 on one SSRC in one sequence space; splitting by payload type invented gaps). Test added.
- **Caches rebuilt with the stable sort:** `<cache>_down` and `<cache>_down_recv` (old ones kept as
  `*_presort`); 789/889 calls identical, 100 differ only in `len_std` (<= 2.3e-13), labels and onsets identical.
  The 18-run scratch grid reproduces **exactly** (90/90 CSVs bit-identical). RTP cache rebuilt.
- Tests (v2): 80 pass. Note: `v2/FINDINGS_TASK6.md`.

## 2026-10-21 (v2: RTP setting -- features and checks only, no model; one packet-order bug fixed)
- **Fix (`v2/qoe_common.load_packets`): stable time sort.** The packet CSVs are not time-ordered (e.g. 313 time
  decreases in one Webex file) and the default (unstable) `sort_values("time")` scrambled packets with equal
  capture times. Found by the RTP sanity check: video SSRCs failed the +1-step validity rule, Webex sometimes
  took audio (PT 111) as video, 47 calls disagreed with the task-2 audit; after the fix 889/889 agree. IP/UDP
  features: identical on 789 calls, `len_std` differs by <= 2.3e-13 (summation order) on 100; labels unchanged.
  The v2 IP/UDP cache (`<cache>_down_recv`) predates the fix -- rebuild before the five-draw rerun. v1 code has
  the same sort; its numbers cannot change beyond that rounding, so it is left unedited. Regression test added.
- `load_packets` also reads `rtp.ssrc` / `rtp.p_type` and keeps the first of comma-separated tshark values for
  every rtp field (IP/UDP features unaffected; `test_no_rtp` still passes).
- **`--setting rtp`** (`rtp_features.py`, `build_calls(setting=)`, cache `<cache>_down_recv_rtp`): IP/UDP
  features unchanged + 12 RTP features (frames completed, frame bytes mean/max, frame gap in media and arrival
  time and their ratio, loss with the 200 ms rule, out-of-order, duplicates, other-payload-type packets/bytes,
  RFC 3550 jitter) and their m3/m5/std5/slope5 transforms; per-call eligibility. `protocol_from_args` refuses
  `--setting rtp` in every model script (ground rule: no model on RTP yet).
- **`27_rtp_feature_check.py`** -> `v2/results/rtp/`: eligibility 299/299, 289/291, 298/299 of the built calls
  (no excluded call has an onset); frames completed vs the received label r = 0.96 / 0.90 / 0.93 pooled at
  shift +1; flags: 25 calls with RTP frames >= 1.5x the label, 8 Webex calls with sequence jumps > 3000
  (97% of Webex losses). Note: `v2/FINDINGS_RTP.md`.
- **Feature dictionary (E10):** `v2/feature_dictionary.py` -> `v2/FEATURE_DICTIONARY.md` (96 rows, coverage
  tested). No feature renamed: only `rtp_jitter_rfc3550_ms` says jitter or delay.
- **Tests (v2):** 73 pass (22 new: `test_rtp_features.py`, `test_feature_dictionary.py`).

## 2026-10-19 (v2: corrected window as default, delivered warning, descriptive cells; numbers scratch only)
- **Corrected window** (`v2/qoe_common.window_rows`, `--window corrected`, default): an alarm on row s is
  credited at horizon h if s + h + 1 <= t <= s + wmax + 1 (`--wmax`, default 10); training targets the same;
  one-to-one (earliest unused alarm per onset) and 5 s cooldown kept. The exact-second rule of the entry below
  is now `--window exact` (renamed from `v2`); `--window v1` unchanged. Delivered warning = t - s - 1 - 0.083 s.
- **Delivered warning outputs:** `score_call` counts `warned_dw3` / `warned_dw5`; `05_cv_eval.delivered_rows`
  (new `cv_<tag>_delivered.csv`); `20_lead_impairment.py` replaces `lead_shares_<app>.csv` (lead >= 1/2/3/5 s vs
  rm_) with `delivered_shares_<app>.csv` (distribution, >= 3 s and >= 5 s with n/N, vs vr_ at every rule and h);
  its impairment split uses delivered >= 0/3/5 s; `21` kind `lead` -> `dw` (all h, vs vr_); `22` columns
  follow. The vr_ control is now one function (`05_cv_eval.vr_control`); the earlier smoke cells are
  reproduced byte-identically.
- **Descriptive cells:** `Q.MIN_CALLS_WITH_ONSET = 20`; 05 meta gains `calls_with_onset` / `descriptive`;
  `v2/06_make_tables.py` and a v2 copy of `07_build_report.py` show counts and point estimates only (no CI, no
  ranking) for such cells -- Webex under the received label (14 calls). `06` also shows vr_ next to rm_.
- **Diagnostic grid (scratch, `v2/scratch/grid/`; draw 0, RF, h = 1/3/5, valF1):** 2 labels x 3 windows. The
  exact window collapses F1 to 0.00-0.05 under both labels; the corrected window with the received label gives
  F1 0.47 / 0.35 / 0.27 at h = 1 (Meet / Teams / Webex, Webex descriptive), RF - vr_ CI clear of 0 at every h on
  Meet and Teams (stop condition not triggered). Note: `v2/FINDINGS_V2_WINDOW.md`.
- **Zero-warning count (v1):** in the reported v1 results (`results/`, RF, valF1, h = 1) 65 of 490 credited
  onsets over five draws had 0 s of delivered warning (alarm on row t - 1); `v2/results/v1_zero_warning.csv`.
- **Tests (v2):** 51 pass (new: corrected/exact/v1/wmax window tests, `test_delivered.py`,
  `test_descriptive.py`).

## 2026-10-19 (protocol v2 code in `v2/`; v1 code in the main folder left as is)
- **`v2/`** is a copy of the pipeline (with the alarm-policy fix below) changed for protocol v2; see
  `v2/README.md`. v1 numbers and code are untouched.
- **E11 received-frame label** (`--label received`, default; `--label decoded` = v1): fps = delta framesReceived
  / real sample spacing on the same track, same grid and missing rules. `qoe_common.label_track` now holds the
  track choice for every label mode; the decoded label is unchanged (identical on 30 of 30 checked calls).
  Calibration with the same bitrate-vs-bytes method (`v2/26_label_v2_check.py`): best lag +1 s in 161/299 Meet,
  266/289 Teams, 270/280 Webex calls -- the same as v1, so the +1 s shift stands. Onsets 45 / 132 / 21 (decoded
  48 / 125 / 27); calls with an onset 37 / 87 / **14** (Webex falls below the pre-set >= 20 rule).
- **E12 horizon rule** (`--window v2`, default; `--window v1` = old window): alarm on row s credited at horizon h
  only for an onset at t = s + h + 1; training target the same; one-to-one and 5 s cooldown kept;
  `delivered_warning_s` = lead - 1 - 0.083 s.
- **E8**: primary random control `vr_<model>` at the model's validation alarm count, same cooldown, mean of 100
  seeds; `rm_<model>` (test count) kept as the second control.
- **E5**: group-level bootstrap over impairment profiles (`boot_weights`); every profile holds one call within
  an app (299 / 291 / 299 groups), so it equals the call bootstrap (unit test checks identical resamples).
- **Tests (v2):** 35 pass, including `test_window_v2.py` (row t-h-1 credited, rows t-h and t-h-2 not, one alarm
  cannot be credited twice, targets, v1 flag), `test_label_received.py`, `test_bootstrap_v2.py`.
- **Smoke run (scratch, `v2/scratch/smoke/`; draw 0, RF, h = 1/3/5, valF1):** recall 4/45, 4/45, 3/45 (Meet),
  12/132, 11/132, 10/132 (Teams), 0/21, 3/21, 0/21 (Webex); F1 0-0.046; FA/h 12-215. RF beats the
  `vr_` control only on Teams (CI excludes 0 at every h). Nothing tuned. Note: `v2/FINDINGS_V2.md`.

## 2026-10-19 (alarm-policy fix and protocol-v2 facts; changes every number once rerun -- not rerun yet)
- **Alarm policy is label-free (`qoe_common.alarm_list`).** Alarms = score >= threshold, then the 5 s cooldown, on
  every second after the first 10 s (`fire_alarms(flag, t >= 10)`); no label is seen. Replaces
  `fire_alarms(flag & v)` in `cv_helpers.score_fold`, `05_cv_eval.run_repeat`/`val_table`/`rate_match_thr`/
  `curve_mats`, `20_lead_impairment.run`, `qoe_common.pick_threshold` and `14_traffic_rule_diag`. `rate_match_thr`
  also no longer uses the test mask for its candidate thresholds. Superseded `01_audit`/`03_baselines` are left
  unchanged so the frozen stage-0 numbers still reproduce.
- **`score_call` uses the mask only for scoring.** Any alarm can be matched to an onset, including one in a masked
  second; an unmatched alarm in a masked second is `deg_alarms` ("alarms during degradation", includes seconds
  without a label), not false. New outputs: `deg_alarms`, `false_alarms_strict`, `fa_per_hour_strict` (every
  unmatched alarm over every monitored hour, `hours_all`) next to `fa_per_hour` (masked hours excluded, as before);
  `alarm_times` per call. `aggregate`, `05.boot`, `cv_helpers.draw_stats`, `21` carry them.
- **Recall at 5/10/20 FA/h uses validation thresholds (E18).** `05`: `cv_<tag>_fa_matched.csv` column `recall` is
  now the faNN rule (threshold by `budget_thr(val_table(...))` on the validation fold) with `fa_per_hour_test`
  beside it; the pooled test-curve read-out is kept only as `oracle_recall*`; pairwise kind `recall_at_FA` is the
  validation version, `oracle_recall_at_FA` the oracle. `20`/`21`: rules valF1, fa5, fa10, fa20. `09`/`10`/`11`:
  `recall_at20` = fa20 rule on validation (source app for transfer) with `fa_at20`; `oracle_recall_at20` separate;
  `22` combines `fa20_*`/`or20_*`/`fas_*` when present. `cv_helpers.fold_thresholds`, `score_fold(rules=...)`,
  `budget_summary` are new. Smoke flags `--models`/`--horizons` added to `05` and `21`.
- **Tests:** `test_label_free_alarms.py` rewritten end to end through `cv_helpers.score_fold` (replacing 20 held-out
  calls' labels leaves every alarm list identical; it fails on 7 subtests if the old policy is swapped back) plus a
  source scan that no script fires alarms other than through `alarm_list`; `test_scoring.py` +3 masked-alarm tests.
  25 tests pass.
- **Smoke runs (scratch, `scratch/smoke_v2/`, not results):** draw 0, RF, h = 1 via `05` (3 apps), `21` (Meet), `10`
  (Meet). They reproduce the hand estimate of the lenient rule in `AUDIT_FINDINGS.md` exactly (0.576 / 0.358 / 0.317).
- **New fact-finding scripts** (outputs in `results/audit/`, no model result): `23_rtp_coverage.py` (downlink RTP
  coverage, payload types, SSRCs), `24_collection_date.py` (collection date / session time vs per-call fps and
  onsets), `25_processing_time.py` (per-row feature + inference time). Summary in `AUDIT_FINDINGS_2.md`.

## 2026-10-19 (audit; no number changed yet)
- **`AUDIT_FINDINGS.md`**: RTP use, alarm policy vs ground truth, threshold selection, time semantics, transfer
  inputs, dataset contents. One problem found: the label mask `v` is applied before the 5 s cooldown
  (`fire_alarms(flag & v)`), so a test call's labels change its alarm list. Not fixed yet; fixing it needs a rerun
  of everything that scores alarms. Scratch estimate (draw 0, RF, h = 1): F1 moves by -0.01..+0.00 if masked
  alarms neither warn nor count, up to +0.08 (Meet) if they may warn.
- **New tests:** `tests/test_no_rtp.py` (passes: deleting every `rtp.*` column leaves features, labels and client
  identical for one call per app, all variants); `tests/test_label_free_alarms.py` (fails until the fix: replacing
  a held-out call's labels changes its alarm list in 3 of 20 Meet calls). Both need the real data and skip without it.

## 2026-10-16 (secondary analyses over five fold draws)
- **`--draw r` added** to `10_estimator_baseline.py`, `11_transfer.py`, `09_feature_importance.py` and
  `20_lead_impairment.py` (folds and random scores seeded 2000 + r; `09` also permutes with seed 7 + r). Outputs
  for r > 0 get a `_draw<r>` suffix, so the draw-0 files are unchanged. Label shifts 0/2 and the uplink/both
  variants rerun via `21_multi_draw.py --label-shift / --variant` into `results/md_shift0`, `md_shift2`, `md_up`,
  `md_both`. New `22_combine_draws.py` combines the per-draw outputs into `estimator_md_<app>.csv`, `transfer_md.csv`,
  `impairment_split_md_<app>.csv` (mean, min-max across draws, 95% call-bootstrap CI of the mean, as in 21);
  `cv_helpers.draw_stats` does the shared bootstrap. New report placeholders `md_shifts`, `md_variants`,
  `md_estimator`, `md_transfer`, `md_impsplit`.
- **Shift sensitivity, corrected.** Five-draw means at h = 1 (shift 0 / 1 / 2): Meet RF 0.54 / 0.45 / 0.36, Teams
  0.36 / 0.32 / 0.30, Webex 0.32 / 0.32 / 0.31. Draw 0 alone (0.52 / 0.50 / 0.34 for Meet) had suggested that
  alignment matters less between 0 and 1 s; with five draws Meet falls steadily with the shift. Report section
  7.8 says this and keeps the old claim visible as a correction.
- **Variants, five draws (h = 1, down / up / both):** Meet 0.45 / 0.22 / 0.44, Teams 0.32 / 0.24 / 0.31, Webex 0.32
  / 0.14 / 0.35. Uplink-only is worse for every app; both-direction is within the draw range of downlink.
- **Estimator, five draws:** forecasting beats the estimate-then-alarm rule on Meet at every horizon; on Teams it
  beats the rule and ties the estimator score at h = 1-3; on Webex the difference from the rule at h = 1 has a CI
  that includes 0.
- **Transfer, five draws (h = 1):** Teams -> Meet loses 0.22 F1 [-0.29, -0.16] (random forest) and 0.18 [-0.25,
  -0.12] (gradient boosting), in every draw and at every horizon. Meet -> Teams: random forest -0.05 [-0.10,
  +0.01], gradient boosting -0.09 [-0.15, -0.04] (draw 0 had both CIs including 0). Pooling: random forest on Meet
  +0.01 [-0.02, +0.04] (draw 0: +0.07 [+0.01, +0.14], a draw effect); only gradient boosting on Meet at h = 1 keeps
  a gain (+0.05 [+0.01, +0.09]). Report section 8.3 rewritten with a correction note.
- **Impairment split, five draws.** No CIs (range across draws instead; onset counts are fixed by the labels).
  The Teams loss effect of draw 0 (0.25 vs 0.49 warned >= 1 s) becomes 0.39 vs 0.46 and its per-draw difference
  changes sign once (-0.24, -0.13, +0.19, -0.03, -0.14): not established. Meet's traffic-shape gap (circular)
  holds in every draw (0.41 vs 0.10 warned >= 3 s). Webex step onsets (fps rule) are warned more often in every draw
  (0.67 vs 0.46; 14 / 13 onsets). Report section 7.6 and the summary rewritten, with a correction note.
- **Report:** sections 6.4, 10 and 11 now say which analyses are five-draw (all except feature importance and the
  Teams recovery-tail check) and list the three draw-0 claims that changed; section 12 lists the five-draw commands.
- **Feature importance stays single-draw (draw 0).** The five-draw run of `09` was stopped for time (each draw
  retrains per family); `results/featimp_in_lab_meet_h1.csv` (draw 0) is the reported file and section 8.2 is
  labelled single-draw. The stopped draws wrote no output files (checked: only the draw-0 CSV and meta exist).
- **Incident (no results used).** The first launch of the secondary queue passed the cache path through nested
  `xargs`/`bash -c` quoting, which stripped the backslashes: scripts wrote a fresh cache to a stray
  `project_code/UsersSarahIbrahimDownloadsvcaml_cache_down` and 16 processes were rebuilding it. All of them were
  killed, including a transfer queue that had been chained to start after them; the stray directory and every
  partial output of that launch were deleted, and the queue was relaunched with forward-slash paths
  (`C:/Users/.../vcaml_cache`). Nothing from the aborted launch is in `results/`.

## 2026-10-16 (stage 5: downstream reruns on the real-spacing labels)
- **New `20_lead_impairment.py`.** Reruns repeat 0 of `05_cv_eval.py` (same seeds; checked: all 27 valF1
  method x horizon aggregates per app identical to the 05 headline) and keeps each onset's matched lead.
  (1) Share of onsets warned >= 1/2/3/5 s ahead next to random scores fired at the same alarm count per test
  fold (valF1 and fa20; 05 rate-matches valF1 only), paired call-bootstrap CIs. Finding: random alarms at the
  same count have similar median leads (3-7 s), so the median lead is not evidence of skill; the shares are
  (e.g. RF valF1 >= 3 s: Meet 0.38 vs 0.06, Teams 0.37 vs 0.10, Webex 0.70 vs 0.04).
  (2) Impairment split: profile cells (f1 throughput, f2/f1 spread, f3 latency tertiles; f5 loss 0 / > 0)
  and onset shape (fps rule, label only; traffic rule, circular), rules fixed before results. No CIs for
  cells with < 10 onsets. Gradual-vs-step difference not established (Meet fps rule labels 45 / 48 onsets
  gradual; only the circular traffic rule shows a gap, in Meet). `results/lead_*`, `impairment_split_*`.
- **`13_alt_labels.py`**: `--fps-source counter_dt` (new default) uses the real-spacing fps and places
  frameHeight and bitrate on the same grid by real sample time; `counter` keeps the superseded mean spacing.
- **Event sweep (`02`)** rerun at shift 1 on the current labels; Webex has 17 calls with an onset under the
  3 s persistence variant (the inclusion rule applies to the primary definition only).
- **Rerun on the current labels (downlink, shift 1 unless stated):** shifts 0/2 (Meet RF h = 1 0.52 / 0.50 /
  0.34), uplink-only and both-direction variants (`results/var_up`, `var_both`; uplink worse everywhere, both
  within -0.05..+0.04 of downlink), estimator baseline (direct RF beats the estimate rule on Meet and Teams),
  feature importance (rate and inter-arrival families matter; no single family indispensable for RF), transfer
  (Teams -> Meet fails, Meet -> Teams not separable from in-app, pooling helps Meet at h = 1), precursors (Meet
  18 / Teams 74 / Webex 16 event windows; Webex shows no pre-onset drop), lag tables, traffic-rule diagnostic,
  alternative labels (`13 --fps-source counter_dt`), profile decoding, recovery-tail sensitivity (now incl. Webex).
- **Found: Meet's reported repeat is the best of five fold draws.** The single-repeat recovery-tail run gave Meet
  RF 0.35 (vs 0.50); the tail onsets were never warned in the primary run, so the gap is a different fold
  assignment (the builder balances onsets, so removing onsets reassigns profiles). Five fold draws
  (`results/repeats5/`, seeds 2000-2004): Meet RF h = 1 mean 0.45, range 0.36-0.50 (all onsets) and 0.42,
  0.35-0.47 (tail onsets dropped). The protocol keeps reporting repeat 0; the report now states its rank and the
  five-draw mean, and lists fold-draw variance as a limitation. No numbers were changed.
- **`07_build_report.py`**: RTP column removed from the audit table (RTP comparison dropped entirely); new
  placeholders `leadshares`, `leadshares_fa20`; `impsplit` reads `impairment_split_<app>.csv`; `droptail` uses
  the calibrated shift and includes Webex; sweep table shows onsets, calls with an onset and rate.
- **Headline = mean across five fold draws (reporting change; no number recomputed differently).** New
  `21_multi_draw.py` runs draws r = 0-4 for every app (seeds 2000 + r, via `20_lead_impairment.run`, which now
  takes a draw and returns out-of-fold scores) and reports, for valF1/fa20 F1, recall, FA/h, oracle recall at
  5/10/20 FA/h and the h = 1 lead-time shares: the mean across draws, the min-max range, and a 95% call-bootstrap
  CI for the mean (same resampled calls in every draw, statistic averaged over draws; paired differences
  likewise). Draw 0 reproduces 05 exactly (Meet RF 0.500, Webex RF 0.303). h = 1 F1: Meet RF 0.45 (0.36-0.50)
  [0.35, 0.54]; Teams RF 0.32 (0.29-0.33) [0.27, 0.37]; Webex HGB 0.34 (0.29-0.36) [0.25, 0.43], RF 0.32, LR 0.30.
  Lead >= 3 s (RF, valF1): Meet 0.30, Teams 0.36, Webex 0.57 vs random 0.04 / 0.12 / 0.04. Report: section 7.1
  (new) and 7.5 use these; per-app detail tables are labelled fold draw 0; secondary analyses are labelled
  single-draw. `07_build_report.py`: placeholders `multidraw`, `multidraw_h3`, `multidraw_h5`, `multidraw_leads`,
  `multidraw_leads_fa20`. Outputs `results/multidraw_<app>.csv`, `multidraw_pairwise_<app>.csv`, `multidraw/`.
- **Report template rewritten** for the real-spacing labels (third correction listed in section 10); old
  template and report frozen in `archive/results_frozen_counter_meandt/`. Unit tests: 19 pass.

## 2026-10-16 (direction and label-timing correction -- the second change to every number)
- **Frozen first.** Every result produced before this entry (traffic of both directions mixed, original
  labels) is kept unchanged in `archive/results_frozen_combined/` (+ `FINAL_REPORT_combined.md`) and is the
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
  calibrated shift; audit/duration/sweep fall back to `archive/results_frozen_combined/` (original labels).
- `13_alt_labels.py --fps-source counter|series` (default counter); `12_decode_profiles.py --variant`;
  `14_traffic_rule_diag.py` includes Webex. Report template rewritten for the corrected pipeline (old
  template in `archive/results_frozen_combined/`).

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
