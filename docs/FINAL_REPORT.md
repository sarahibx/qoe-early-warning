# Early warning of video-call quality degradation from encrypted traffic: results on the vcaml in-lab data

Status: 2026-10-16, stage 5 (real-spacing frame-rate labels). Tables are generated from the saved result files
by `07_build_report.py` (no table is typed by hand); prose numbers were checked against those tables. Three
corrections have each changed every number (section 10). Earlier versions are frozen and listed in
`TIMELINE.md`; the previous report is `results_frozen_counter_meandt/FINAL_REPORT_counter_meandt.md`.

## 1. Summary

**Question.** Can a passive observer who sees only packet sizes and timing warn 1, 3 or 5 seconds
before the received frame rate drops sharply? Onset = fps <= 0.6 x baseline for >= 2 consecutive
seconds (baseline = median of the previous 10 non-degraded seconds; first 10 s skipped; baselines
under 10 fps excluded). A warning at second s counts for an onset at t if h <= t - s <= 10. Matching is
one-to-one; false alarms are counted per monitored hour.

**Primary setting:** downlink-only features; frame rate = frames decoded since the previous stats sample divided
by that sample's real spacing, with seconds that have no sample left missing (never 0 fps); labels at the
calibrated alignment (shift 1 s, section 6). Data: vcaml in-lab, 299 Meet calls (48 onsets in 38 calls), 291
Teams calls (125 in 81) and 299 Webex calls (27 in 21). Results are pooled out-of-fold predictions.

**How numbers are reported.** Every headline number is the **mean across five fold draws** (fold seeds
2000-2004), followed by the min-max range across draws and a 95% call-level bootstrap CI for that mean (the
same resampled calls in every draw). A single draw can sit anywhere in the range: for Meet random forest, draw 0
(the one shown in the detailed tables) is the highest of the five. The bootstrap CI alone understates the
uncertainty, because the choice of folds moves the result as well; read the CI and the range together.

- **Meet: the clearest signal.** At h = 1, random forest reaches event-F1 **0.45 (range 0.36-0.50 across five
  fold draws; 95% CI 0.35-0.54)** at 20.3 false alarms/hour, and gradient boosting 0.40 (0.31-0.44). Random
  scores fired at the same alarm count get 0.04. Recall at a fixed 20 false alarms/hour is 0.49 (0.44-0.58; CI
  0.35-0.67). Random forest beats logistic regression (+0.16 [+0.08, +0.24]), the traffic rule (+0.26 [+0.18,
  +0.34]) and, narrowly, gradient boosting (+0.05 [+0.00, +0.10]).
- **Teams: weak.** Random forest 0.32 (0.29-0.33; CI 0.27-0.37) at 53.6 false alarms/hour and gradient boosting
  0.31 (0.29-0.33), not separable; every method averages 0.25-0.32. Recall at 20 false alarms/hour is 0.18-0.19.
  Random forest beats the traffic rule (+0.07 [+0.03, +0.12]) and, barely, logistic regression (+0.04 [+0.00,
  +0.08]).
- **Webex: present but rests on 27 onsets.** Gradient boosting 0.34 (0.29-0.36; CI 0.25-0.43), random forest
  0.32 (0.29-0.38), logistic regression 0.30 (0.29-0.32), at 18-20 false alarms/hour; not separable from each
  other, all 0.21-0.25 above the traffic rule (CIs exclude 0). Recall at 20 false alarms/hour is 0.60-0.65 (CIs 0.34-0.89).
  Webex has 21 calls with an onset, just above the pre-set inclusion rule (>= 20).
- **Warning budget (the central question).** The median lead of 4-6 s is *not* evidence of skill: random
  alarms fired at the same alarm count have similar median leads (3-7 s), because whatever they hit lands
  anywhere in the 10 s window. The share of onsets warned at least x seconds ahead is. At the F1-optimal
  threshold, h = 1 random forest warns **30% (25-38%) of Meet onsets at least 3 s ahead** against 4% for
  rate-matched random, **36% (30-42%) of Teams onsets** against 12%, and **57% (41-70%) of Webex onsets**
  against 4%; at >= 5 s, 22% / 26% / 48% against 2% / 9% / 3%. Every difference from random excludes 0. At the
  20/hour validation budget (realised 13-15/hour) the >= 3 s shares are 25% (Meet), 13% (Teams) and 45% (Webex).
- **Impairment type.** Onsets concentrate in high-latency profiles (Meet 39 of 48) and low-throughput profiles
  (Teams 73 of 125, Webex 23 of 27). A gradual-vs-step difference in warning time is **not established**: the
  rule based on the frame rate itself does not separate Meet onsets (45 of 48 count as gradual), and the one
  gap that holds in every draw (Meet, traffic-based shape: 41% vs 10% warned >= 3 s, five-draw means) is partly
  built in, because the models see the same packets. In Webex, step onsets by the frame-rate rule are warned
  more often in every draw (67% vs 46%), but on only 14 and 13 onsets. A Teams loss effect seen in fold draw 0 does not survive
  five draws (section 7.6).
- **Longer horizons are harder** (random forest, mean of five draws: Meet 0.45 / 0.27 / 0.23 at h = 1 / 3 / 5;
  Teams 0.32 / 0.25 / 0.21; Webex holds up best, 0.32 / 0.31 / 0.28).
- **Direction matters** (five-draw means). Uplink-only features are much worse for Meet (random forest F1 0.22 vs
  0.45) and Webex (0.14 vs 0.32) and somewhat worse for Teams (0.24 vs 0.32). Adding uplink counts and ratios to
  downlink ("both") changes h = 1 F1 by -0.01 to +0.03, with overlapping CIs.
- **Alignment matters, mostly for Meet** (five-draw means). Meet h = 1 random forest F1 is 0.54 / 0.45 / 0.36 at
  label shift 0 / 1 / 2 s (ranges 0.52-0.56 / 0.36-0.50 / 0.33-0.39), so one second of misalignment moves Meet by
  about 0.09 either way; Teams 0.36 / 0.32 / 0.30; Webex is flat (0.32 / 0.32 / 0.31). The calibrated shift is 1.
- **Forecasting beats estimating current quality** (five-draw means). Alarming on a regressor's fps estimate
  loses to the direct model on Meet at h = 1 (fixed rule -0.18 [-0.31, -0.05], tuned score -0.19 [-0.29, -0.09]),
  on Teams against the fixed rule (-0.09 [-0.15, -0.03]; the tuned score ties at h = 1-3) and on Webex at h = 3
  and 5 (section 8.1).
- The real-world data cannot be used with this onset definition (clips <= 29 s, not contiguous; section 4).

## 2. Data and setup

- Data: vcaml in-lab (893 calls: Meet 300, Teams 293, Webex 300) and real-world (3661 calls), 4554
  calls in `manifest.csv`; 118 packet captures have no label file. The pipeline builds 889 of the 893
  in-lab calls (3 have no inbound video stat, 1 a too-short frame counter).
- Data and caches live outside the repo (`Downloads\vcaml_data`; caches `Downloads\vcaml_cache_down`,
  `_up`, `_both` for the current labels, `*_meandt` for the superseded ones, and the original `vcaml_cache`);
  pass `--cache` on every script.
- Code changes are logged in `CHANGELOG.md`; the sequence of result versions is in `TIMELINE.md`.

## 3. Audit

### 3.1 Onsets under each label version

| app | labels | label shift (s) | calls | hours | onsets | calls with an onset | onsets/h |
|---|---|---|---|---|---|---|---|
| meet | framesPerSecond series (original) | 0 | 299 | 3.05 | 60 | 46 | 19.6 |
| meet | counter / mean spacing (superseded) | 0 | 299 | 3.16 | 79 | 68 | 25.0 |
| meet | counter / real spacing (current) | 0 | 299 | 3.14 | 54 | 41 | 17.2 |
| meet | counter / real spacing (current) | 1 | 299 | 3.14 | 48 | 38 | 15.3 |
| meet | counter / real spacing (current) | 2 | 299 | 3.14 | 42 | 35 | 13.4 |
| teams | framesPerSecond series (original) | 0 | 291 | 4.12 | 69 | 52 | 16.7 |
| teams | counter / mean spacing (superseded) | 0 | 291 | 4.42 | 138 | 87 | 31.2 |
| teams | counter / real spacing (current) | 0 | 291 | 4.46 | 127 | 81 | 28.5 |
| teams | counter / real spacing (current) | 1 | 291 | 4.46 | 125 | 81 | 28.1 |
| teams | counter / real spacing (current) | 2 | 291 | 4.46 | 124 | 79 | 27.8 |
| webex | framesPerSecond series (original) | 0 | 300 | 3.83 | 2 | 2 | 0.5 |
| webex | counter / mean spacing (superseded) | 0 | 299 | 4.06 | 47 | 38 | 11.6 |
| webex | counter / real spacing (current) | 0 | 299 | 4.13 | 30 | 21 | 7.3 |
| webex | counter / real spacing (current) | 1 | 299 | 4.13 | 27 | 21 | 6.5 |
| webex | counter / real spacing (current) | 2 | 299 | 4.13 | 24 | 20 | 5.8 |

At the calibrated shift the current labels give 48 Meet, 125 Teams and 27 Webex onsets, in 38, 81 and 21
calls. Webex therefore still meets the >= 20 calls-with-an-onset rule set before the analysis (21 calls),
so it stays in; had it fallen below 20 it would have been dropped. It is the most fragile of the three apps.
Compared with the superseded mean-spacing labels, Meet lost 26 onsets, Teams 11 and Webex 17 (section 6.2).

**Onset gallery.** `19_onset_gallery.py` plots 20 randomly sampled onsets per app (seed 42) with the current
and superseded labels and the downlink packet rate (`results/onset_gallery_<app>.png`). By eye, about 17 of
20 are genuine drops or freezes for Meet and for Teams; the rest are stuttering calls or rest on sparse
samples. Webex onsets are mostly freezes followed by catch-up spikes: 9 of its 20 sampled onset seconds
decode zero frames, but the downlink packet rate in the onset second is at the median of the previous 5 s
(median ratio 1.01, against 0.69 for Meet and 0.84 for Teams). Webex freezes therefore do not show up as a
same-second traffic drop.

### 3.2 Original audit (original labels, mixed directions; kept for reference)

| dataset | app | calls listed | calls loaded | hours | events | calls with event |
|---|---|---|---|---|---|---|
| in_lab | meet | 300 | 299 | 3.05 | 60 | 46 |
| in_lab | teams | 293 | 291 | 4.12 | 69 | 52 |
| in_lab | webex | 300 | 300 | 3.83 | 2 | 2 |
| real_world | meet | 550 | 540 | 2.52 | 1 | 1 |
| real_world | teams | 604 | 399 | 2.09 | 0 | 0 |
| real_world | webex | 2507 | 1987 | 9.58 | 3 | 3 |

## 4. Why the real-world data is out of scope

| dataset | app | calls | median s | % calls >= 20 s | % calls >= 30 s | max s |
|---|---|---|---|---|---|---|
| in_lab | meet | 299 | 38 | 99.3% | 93.3% | 39 |
| in_lab | teams | 291 | 53 | 98.6% | 94.5% | 67 |
| in_lab | webex | 300 | 48 | 98.7% | 90.7% | 65 |
| real_world | meet | 540 | 18 | 1.5% | 0.0% | 23 |
| real_world | teams | 399 | 20 | 50.1% | 0.0% | 25 |
| real_world | webex | 1987 | 18 | 15.2% | 0.0% | 29 |

No real-world call reaches 30 s, but the onset definition needs 10 s of startup plus a 10 s baseline
before it can fire. The clips are also not parts of a longer call: for 0 of the roughly 2,900
consecutive clip pairs within a client folder does the next clip start within 5 s of the previous one
ending; the median gap is about 30 min (Webex) to 1.5-2 h (Meet, Teams). (Durations come from the
original labels; the conclusion does not depend on the label fixes.)

## 5. Event-definition sweep (current labels, shift 1, in-lab)

| variant | Meet onsets (calls with one), per hour | Teams | Webex |
|---|---|---|---|
| rel drop>=30%, 2s | 70 (53), 22.3/h | 141 (86), 31.6/h | 29 (23), 7.0/h |
| rel drop>=30%, 3s | 55 (46), 17.5/h | 102 (71), 22.9/h | 20 (17), 4.8/h |
| rel drop>=40%, 2s | 48 (38), 15.3/h | 125 (81), 28.1/h | 27 (21), 6.5/h |
| rel drop>=40%, 3s | 38 (35), 12.1/h | 84 (61), 18.9/h | 20 (17), 4.8/h |
| rel drop>=50%, 2s | 37 (28), 11.8/h | 99 (67), 22.2/h | 29 (21), 7.0/h |
| rel drop>=50%, 3s | 25 (22), 8.0/h | 71 (52), 15.9/h | 20 (17), 4.8/h |
| fixed <15 fps, 2s | 78 (49), 24.8/h | 222 (77), 49.8/h | 23 (12), 5.6/h |
| fixed <15 fps, 3s | 60 (43), 19.1/h | 123 (64), 27.6/h | 15 (11), 3.6/h |

The primary definition (40%, 2 s) is the third row. Requiring 3 s instead of 2 s cuts onsets by about a
fifth for Meet and a third for Teams. Webex keeps >= 20 calls with an onset under every 2 s relative-drop
variant (21-23 calls) but falls to 17 calls with 3 s persistence and 12 with the fixed threshold, so Webex
results hold only for 2 s definitions. A fixed 15 fps threshold nearly doubles Teams' onsets (222 against 125).
Counts are not monotone in the drop size (Webex: 29 / 27 / 29 at 30 / 40 / 50%) because the threshold also
decides which seconds enter the baseline and where a degraded run breaks: a long dip that is one run at 40% can
split into two runs, and two onsets, at 50%. A second with a missing label also breaks a run.

## 6. Evaluation protocol

### 6.1 Direction: identifying the client in hashed captures

The packet CSVs carry hashed IP addresses, so the original loader never found the client and treated
every packet as downlink. The corrected loader (`qoe_common.identify_client`, checked by
`15_direction_check.py`) picks as client the address present in the most packets. When a relay is
present in nearly as many (>= 95% of the client's share), it picks the candidate with more distinct
peers: the client talks to 4-5 addresses, the relay to 0-1. Packets that do not involve the client are
dropped.

| app | calls | client share of packets, median | calls with a relay in >= 95% of the client's share | flag: client < 95% of packets | flag: unresolved tie | downlink share of bytes | downlink share of packets |
|---|---|---|---|---|---|---|---|
| meet | 300 | 0.991 (min 0.973) | 229 | 0 | 0 | 0.94 | 0.65 |
| teams | 293 | 0.996 (min 0.757) | 188 | 2 | 0 | 0.98 | 0.83 |
| webex | 300 | 0.995 (min 0.973) | 28 | 0 | 0 | 0.99 | 0.84 |

Median per-call Pearson correlation with the label (best lag searched over -5..+5):

| app | series | downlink r, lag 0 (best lag) | uplink r | combined r | calls downlink > uplink | calls downlink > combined |
|---|---|---|---|---|---|---|
| meet | bytes/s vs label bitrate | 0.26 (0.71) | 0.06 (0.37) | 0.26 (0.72) | 247/299 | 172/299 |
| meet | packets/s vs label packet rate | 0.20 (0.64) | 0.16 (0.42) | 0.19 (0.57) | 206/299 | 142/299 |
| teams | bytes/s vs label bitrate | 0.88 (0.99) | 0.20 (0.41) | 0.88 (0.99) | 289/289 | 211/289 |
| teams | packets/s vs label packet rate | 0.83 (0.96) | 0.16 (0.34) | 0.83 (0.95) | 289/289 | 258/289 |
| webex | bytes/s vs label bitrate | 0.84 (0.99) | 0.01 (0.19) | 0.83 (0.98) | 279/280 | 247/280 |
| webex | packets/s vs label packet rate | 0.71 (0.94) | 0.11 (0.30) | 0.65 (0.84) | 265/280 | 222/280 |

There are no unresolved ties, and only 2 Teams calls have the client in fewer than 95% of packets.
Downlink is validated against the label: its packet rate tracks the label's packet rate much better
than the uplink does (best-lag medians 0.64 / 0.96 / 0.94 for Meet / Teams / Webex, against 0.42 / 0.34
/ 0.30 for uplink), and better than all traffic combined (0.57 / 0.95 / 0.84). On bytes, downlink and
combined cannot be told apart because downlink carries 94-99% of the bytes. Meet's agreement is the
weakest: lag-0 correlations are low (0.26 bytes), and in 52 of 299 Meet calls the downlink bytes do not
track the label bitrate better than the uplink bytes.

### 6.2 Labels: frame rate from the `framesDecoded` counter with real sample spacing

Three label versions have been used (`TIMELINE.md`):
1. **`framesPerSecond` series (original).** Chrome omits it in some seconds (15-18% of in-lab calls have
   gaps). The pipeline placed sample k at second k, so missing seconds (typically freezes) vanished and later
   labels slid earlier.
2. **Counter / mean spacing (superseded).** fps = difference of the cumulative `framesDecoded` counter divided
   by the *average* sample spacing. The onset sanity check (`18_onset_sanity.py`) showed that a late stats
   sample then looks like an fps drop followed by a spike: only 3 of Meet's 27 onsets that the original labels
   did not have survived when the real spacing was used, and those onsets showed no downlink packet drop.
3. **Counter / real spacing (current).** Each sample's real spacing is recovered from counter/rate pairs whose
   rates webrtc-internals computes with the true timestamps (video packets, video bytes, or an audio track's
   packets): dt_k = delta(counter)_k / rate_k. It is known for about 99% of samples (5th-95th percentile
   0.99-1.00 s). fps = frames since the previous sample / dt_k; each sample lands on the 1 Hz grid second
   nearest its real time; a grid second without a sample is **missing, never 0 fps**. A unit test
   (`tests/test_labels.py`) feeds jittered sample spacing at a constant frame rate and checks that the label
   stays steady and no onset fires (the mean-spacing version fails it).

The onset rule itself is unchanged throughout.

### 6.3 Alignment calibration

Per call, `15_direction_check.py` finds the lag L that maximises corr(downlink bytes in bin k, label
bitrate at sample k+L), with the label rates placed on the grid by real sample time like the labels. L > 0
means the label is L samples late.

| app | matched series | calls | median offset (s) | mode | calls at mode | within +-1 of mode | IQR | distribution {offset: calls} |
|---|---|---|---|---|---|---|---|---|
| meet | bytes | 299 | +1 | +1 | 54% | 76% | +1 to +2 | {"-5": 6, "-4": 2, "-3": 6, "-2": 1, "-1": 3, "0": 5, "1": 161, "2": 62, "3": 21, "4": 16, "5": 16} |
| meet | pkts | 299 | +1 | +1 | 46% | 71% | +1 to +2 | {"-5": 2, "-4": 4, "-3": 5, "-2": 4, "-1": 9, "0": 5, "1": 137, "2": 69, "3": 38, "4": 18, "5": 8} |
| teams | bytes | 289 | +1 | +1 | 92% | 100% | +1 to +1 | {"0": 9, "1": 266, "2": 14} |
| teams | pkts | 289 | +1 | +1 | 91% | 100% | +1 to +1 | {"0": 8, "1": 262, "2": 18, "3": 1} |
| webex | bytes | 280 | +1 | +1 | 96% | 99% | +1 to +1 | {"-1": 1, "0": 3, "1": 270, "2": 5, "5": 1} |
| webex | pkts | 280 | +1 | +1 | 90% | 96% | +1 to +1 | {"-4": 1, "-2": 2, "-1": 1, "0": 12, "1": 252, "2": 5, "3": 4, "4": 1, "5": 2} |

Recalibrated on the current labels, the offset is still +1 s for every app, and tighter than before: 54% of
Meet, 92% of Teams and 96% of Webex calls sit exactly at +1 on bytes (76%, 100% and 99% within +-1; previously
48%, 79% and 91% at +1). +1 is the counter convention itself: the sample at k+1 counts what arrived during
bin k = [t0+k, t0+k+1). So the primary label shift is S = 1 for every app (`results/calibration.json`): the
label at second t is the counter fps at t+1. Meet's interquartile range is still +1 to +2, so shifts 0 and 2
are reported as sensitivity.

### 6.4 Folds, features, methods, scoring

- **Folds:** grouped 5-fold over impairment-profile ids (equal to the call within an app; each profile is
  shared by 2-3 calls across apps), balanced by onset count and call count. Test = fold k, validation =
  fold k+1, training = the other three, so every call is tested exactly once. *Deviation from the
  plan:* rotating folds instead of `StratifiedGroupKFold` with a 20% inner validation split. The greedy
  builder balances onsets per fold directly, which `StratifiedGroupKFold` cannot do because it stratifies
  per-second labels, and a whole held-out fold gives each threshold a validation set of disjoint groups.
- **Features (`--variant`):** causal per-second statistics (packet and byte rates, packet sizes,
  inter-arrival statistics, burst counts, silent seconds) plus 3- and 5-second context.
  - `down` (primary): computed on downlink packets only.
  - `up`: the same statistics on uplink packets only.
  - `both`: downlink statistics plus uplink packets, uplink bytes, and the uplink/downlink byte and
    packet ratios.
  - Unit tests confirm all variants are causal (features at second s do not change when later packets
    change).
- **Methods:** logistic regression, random forest, gradient boosting, a non-learning traffic rule
  (relative byte-rate drop), random scores, and a never-alarm baseline. One model per horizon, trained to
  predict "an onset occurs between h and 10 s ahead". Seconds with a missing label are not scored.
- **Alarms and scoring:** an alarm starts a 5 s cooldown. Alarms in the first 10 s, or while a degraded
  episode lasts (from the onset until fps is back above 0.8 x the baseline at that onset), are not scored,
  and those seconds leave the monitored hours. Matching is strictly one-to-one (each onset takes the
  earliest unused alarm in [t-10, t-h]). Unmatched and duplicate alarms count as false; a false-alarm
  rate with duplicates ignored is also reported.
- **Thresholds:** `valF1` maximises event-F1 on the validation fold (ties -> fewer false alarms); `fa20` takes
  the largest validation recall with <= 20 false alarms/hour. Recall at 5/10/20 false alarms/hour is also read
  off the pooled out-of-fold curve; it is threshold-free and not a deployable operating point.
- **Random baselines:** "random" fires random scores at a validation-tuned threshold. "Rate-matched
  random" fires random scores at each method's own alarm count per test fold (label-free).
- **Fold draws and CIs:** each analysis is a full 5-fold CV for one *fold draw* (fold assignment and random
  scores seeded 2000 + r). Headline metrics (section 7.1, 7.5) are computed for five draws (r = 0-4,
  `21_multi_draw.py`) and reported as the mean across draws, the min-max range across draws, and a 95% CI for
  the mean: a call-level bootstrap (1,000 resamples, seed 12345) that resamples the same calls in every draw,
  computes the statistic per draw and averages over draws. Paired differences use the same resamples. The CI
  describes call sampling given these five draws; the range shows how far one draw can move. A single draw's
  bootstrap CI (the detailed tables in sections 7.2-7.4) understates the uncertainty. The secondary analyses
  (feature variants, label shifts, estimator, transfer, impairment split) are also run for the same five draws
  and reported the same way (`22_combine_draws.py`). Single-draw (draw 0), labelled where they appear: feature importance
  (section 8.2) and the Teams recovery-tail check (the Meet one has five draws, section 7.8).

## 7. Results (downlink features, calibrated alignment)

### 7.1 Headline: mean across five fold draws

h = 1 (threshold = best F1 on the validation fold; recall at 20 false alarms/hour read off the pooled score
curve; rate-matched random = random scores fired at the method's alarm count):

| app | method | F1: mean (range) [95% CI] | recall: mean (range) | FA/h: mean (range) | recall @ 20 FA/h: mean (range) [95% CI] | rate-matched random F1: mean (range) |
|---|---|---|---|---|---|---|
| meet | random_forest | 0.45 (0.36-0.50) [0.35, 0.54] | 0.53 (0.46-0.60) | 20.3 (12.7-24.9) | 0.49 (0.44-0.58) [0.35, 0.67] | 0.04 (0.02-0.07) |
| meet | hgb | 0.40 (0.31-0.44) [0.31, 0.48] | 0.57 (0.48-0.65) | 30.5 (21.5-37.6) | 0.40 (0.35-0.46) [0.30, 0.58] | 0.05 (0.04-0.06) |
| meet | logreg | 0.29 (0.25-0.31) [0.21, 0.37] | 0.46 (0.33-0.54) | 41.1 (20.5-56.7) | 0.25 (0.19-0.27) [0.15, 0.38] | 0.06 (0.04-0.10) |
| meet | traffic_change | 0.19 (0.18-0.20) [0.13, 0.25] | 0.50 (0.46-0.52) | 90.7 (85.6-102.7) | 0.00 (0.00-0.00) [0.00, 0.00] | 0.07 (0.05-0.09) |
| meet | random | 0.07 (0.06-0.09) [0.05, 0.10] | 0.32 (0.19-0.48) | 176.8 (69.4-270.4) | 0.04 (0.00-0.08) [0.01, 0.08] | -- |
| teams | random_forest | 0.32 (0.29-0.33) [0.27, 0.37] | 0.45 (0.37-0.54) | 53.6 (43.9-74.7) | 0.18 (0.16-0.21) [0.13, 0.27] | 0.10 (0.08-0.13) |
| teams | hgb | 0.31 (0.29-0.33) [0.27, 0.36] | 0.39 (0.34-0.46) | 42.2 (28.3-65.6) | 0.19 (0.14-0.23) [0.15, 0.25] | 0.09 (0.08-0.12) |
| teams | logreg | 0.28 (0.26-0.29) [0.23, 0.33] | 0.53 (0.46-0.62) | 91.0 (82.1-109.2) | 0.07 (0.06-0.09) [0.04, 0.12] | 0.11 (0.09-0.13) |
| teams | traffic_change | 0.25 (0.24-0.26) [0.20, 0.30] | 0.49 (0.46-0.53) | 95.7 (81.8-109.8) | 0.11 (0.11-0.11) [0.04, 0.16] | 0.11 (0.08-0.12) |
| teams | random | 0.12 (0.10-0.14) [0.10, 0.15] | 0.43 (0.30-0.51) | 212.3 (173.6-275.0) | 0.04 (0.02-0.07) [0.03, 0.06] | -- |
| webex | random_forest | 0.32 (0.29-0.38) [0.24, 0.40] | 0.61 (0.48-0.74) | 19.9 (9.2-27.9) | 0.60 (0.56-0.63) [0.43, 0.85] | 0.02 (0.00-0.05) |
| webex | hgb | 0.34 (0.29-0.36) [0.25, 0.43] | 0.61 (0.56-0.70) | 17.9 (15.1-23.6) | 0.65 (0.56-0.70) [0.47, 0.86] | 0.02 (0.00-0.06) |
| webex | logreg | 0.30 (0.29-0.32) [0.22, 0.41] | 0.54 (0.48-0.59) | 17.9 (13.5-21.0) | 0.65 (0.63-0.67) [0.34, 0.89] | 0.02 (0.00-0.04) |
| webex | traffic_change | 0.09 (0.07-0.10) [0.05, 0.14] | 0.52 (0.33-0.63) | 86.3 (69.9-108.0) | 0.00 (0.00-0.00) [0.00, 0.00] | 0.03 (0.02-0.04) |
| webex | random | 0.04 (0.03-0.05) [0.02, 0.06] | 0.39 (0.22-0.59) | 185.6 (76.1-325.9) | 0.03 (0.00-0.07) [0.00, 0.06] | -- |

h = 3:

| app | method | F1: mean (range) [95% CI] | recall: mean (range) | FA/h: mean (range) | recall @ 20 FA/h: mean (range) [95% CI] | rate-matched random F1: mean (range) |
|---|---|---|---|---|---|---|
| meet | random_forest | 0.27 (0.21-0.31) [0.19, 0.34] | 0.42 (0.27-0.52) | 40.8 (30.8-65.5) | 0.21 (0.17-0.23) [0.13, 0.32] | 0.04 (0.03-0.06) |
| meet | hgb | 0.22 (0.19-0.25) [0.15, 0.28] | 0.40 (0.29-0.46) | 51.6 (40.6-57.7) | 0.20 (0.17-0.23) [0.12, 0.29] | 0.04 (0.04-0.06) |
| meet | logreg | 0.20 (0.14-0.22) [0.12, 0.26] | 0.31 (0.21-0.38) | 43.5 (32.8-55.2) | 0.19 (0.15-0.23) [0.10, 0.30] | 0.05 (0.03-0.07) |
| meet | traffic_change | 0.11 (0.10-0.13) [0.07, 0.16] | 0.32 (0.27-0.35) | 102.9 (80.7-126.6) | 0.00 (0.00-0.00) [0.00, 0.00] | 0.05 (0.04-0.07) |
| meet | random | 0.07 (0.06-0.08) [0.05, 0.09] | 0.33 (0.25-0.46) | 207.7 (150.1-285.5) | 0.03 (0.00-0.06) [0.01, 0.06] | -- |
| teams | random_forest | 0.25 (0.22-0.29) [0.21, 0.29] | 0.36 (0.30-0.45) | 61.9 (38.6-102.3) | 0.15 (0.12-0.19) [0.11, 0.20] | 0.09 (0.08-0.09) |
| teams | hgb | 0.25 (0.22-0.28) [0.20, 0.29] | 0.42 (0.31-0.49) | 76.3 (51.6-85.5) | 0.16 (0.10-0.18) [0.12, 0.20] | 0.10 (0.08-0.11) |
| teams | logreg | 0.22 (0.20-0.24) [0.18, 0.27] | 0.48 (0.41-0.58) | 110.5 (81.5-138.1) | 0.05 (0.04-0.06) [0.02, 0.09] | 0.09 (0.07-0.10) |
| teams | traffic_change | 0.18 (0.17-0.19) [0.15, 0.22] | 0.36 (0.28-0.41) | 99.2 (79.3-114.5) | 0.08 (0.08-0.08) [0.03, 0.13] | 0.10 (0.08-0.11) |
| teams | random | 0.11 (0.10-0.11) [0.09, 0.13] | 0.36 (0.34-0.38) | 210.2 (185.1-238.0) | 0.04 (0.02-0.07) [0.02, 0.06] | -- |
| webex | random_forest | 0.31 (0.29-0.39) [0.24, 0.39] | 0.63 (0.56-0.74) | 22.0 (14.4-28.9) | 0.60 (0.52-0.67) [0.36, 0.82] | 0.02 (0.00-0.06) |
| webex | hgb | 0.31 (0.28-0.33) [0.24, 0.39] | 0.59 (0.52-0.67) | 19.0 (14.1-22.3) | 0.47 (0.37-0.63) [0.34, 0.76] | 0.02 (0.00-0.04) |
| webex | logreg | 0.30 (0.27-0.33) [0.22, 0.39] | 0.61 (0.52-0.67) | 22.1 (17.4-28.6) | 0.47 (0.30-0.67) [0.31, 0.84] | 0.02 (0.00-0.04) |
| webex | traffic_change | 0.08 (0.06-0.10) [0.04, 0.13] | 0.44 (0.30-0.56) | 79.5 (70.2-90.9) | 0.00 (0.00-0.00) [0.00, 0.00] | 0.03 (0.01-0.05) |
| webex | random | 0.03 (0.02-0.05) [0.02, 0.05] | 0.29 (0.11-0.56) | 164.8 (76.1-321.3) | 0.03 (0.00-0.07) [0.00, 0.06] | -- |

h = 5:

| app | method | F1: mean (range) [95% CI] | recall: mean (range) | FA/h: mean (range) | recall @ 20 FA/h: mean (range) [95% CI] | rate-matched random F1: mean (range) |
|---|---|---|---|---|---|---|
| meet | random_forest | 0.23 (0.20-0.28) [0.15, 0.30] | 0.29 (0.25-0.33) | 30.2 (21.0-47.9) | 0.17 (0.15-0.21) [0.09, 0.29] | 0.02 (0.00-0.04) |
| meet | hgb | 0.18 (0.15-0.22) [0.12, 0.24] | 0.26 (0.21-0.31) | 37.9 (25.4-46.9) | 0.20 (0.12-0.25) [0.12, 0.28] | 0.02 (0.01-0.03) |
| meet | logreg | 0.13 (0.12-0.19) [0.08, 0.18] | 0.25 (0.17-0.31) | 59.1 (37.6-90.0) | 0.11 (0.06-0.15) [0.04, 0.19] | 0.03 (0.01-0.04) |
| meet | traffic_change | 0.10 (0.06-0.12) [0.06, 0.14] | 0.28 (0.23-0.31) | 108.2 (71.9-189.7) | 0.00 (0.00-0.00) [0.00, 0.00] | 0.04 (0.02-0.05) |
| meet | random | 0.06 (0.05-0.07) [0.04, 0.08] | 0.30 (0.25-0.35) | 229.2 (199.0-277.7) | 0.02 (0.00-0.04) [0.00, 0.05] | -- |
| teams | random_forest | 0.21 (0.18-0.24) [0.17, 0.25] | 0.37 (0.31-0.45) | 85.6 (49.8-135.9) | 0.12 (0.10-0.14) [0.09, 0.17] | 0.09 (0.06-0.10) |
| teams | hgb | 0.20 (0.17-0.23) [0.16, 0.24] | 0.32 (0.22-0.39) | 72.6 (53.8-94.9) | 0.12 (0.11-0.14) [0.09, 0.16] | 0.08 (0.07-0.09) |
| teams | logreg | 0.21 (0.19-0.22) [0.17, 0.25] | 0.40 (0.34-0.46) | 94.3 (76.8-110.7) | 0.05 (0.04-0.07) [0.02, 0.09] | 0.08 (0.06-0.10) |
| teams | traffic_change | 0.16 (0.15-0.17) [0.12, 0.20] | 0.32 (0.27-0.36) | 106.9 (94.3-112.9) | 0.06 (0.06-0.06) [0.02, 0.11] | 0.08 (0.06-0.10) |
| teams | random | 0.09 (0.09-0.09) [0.07, 0.11] | 0.37 (0.26-0.46) | 258.2 (163.3-331.6) | 0.04 (0.02-0.07) [0.02, 0.05] | -- |
| webex | random_forest | 0.28 (0.26-0.31) [0.22, 0.34] | 0.56 (0.48-0.59) | 21.9 (17.1-26.3) | 0.51 (0.37-0.59) [0.32, 0.72] | 0.01 (0.00-0.05) |
| webex | hgb | 0.24 (0.18-0.29) [0.17, 0.31] | 0.55 (0.26-0.70) | 25.2 (14.4-28.9) | 0.30 (0.19-0.41) [0.23, 0.59] | 0.03 (0.00-0.06) |
| webex | logreg | 0.25 (0.19-0.29) [0.17, 0.31] | 0.51 (0.33-0.59) | 22.8 (19.4-26.6) | 0.27 (0.19-0.41) [0.21, 0.71] | 0.02 (0.00-0.06) |
| webex | traffic_change | 0.04 (0.04-0.06) [0.02, 0.07] | 0.32 (0.19-0.44) | 119.8 (74.2-211.7) | 0.00 (0.00-0.00) [0.00, 0.00] | 0.03 (0.01-0.05) |
| webex | random | 0.03 (0.01-0.04) [0.01, 0.04] | 0.25 (0.11-0.48) | 164.6 (122.4-315.4) | 0.02 (0.00-0.07) [0.00, 0.05] | -- |

Paired differences of the five-draw mean (h = 1, F1), [95% CI]:
- **Meet:** random forest over gradient boosting +0.05 [+0.00, +0.10], over logistic regression +0.16 [+0.08,
  +0.24], over the traffic rule +0.26 [+0.18, +0.34], over rate-matched random +0.41 [+0.31, +0.50].
- **Teams:** random forest and gradient boosting tie (+0.00 [-0.02, +0.02]); random forest over logistic
  regression +0.04 [+0.00, +0.08], over the traffic rule +0.07 [+0.03, +0.12], over rate-matched random +0.22
  [+0.17, +0.27].
- **Webex:** the three learned models are not separable (pairwise differences +0.02 to +0.04, CIs include 0); each is
  0.21-0.25 above the traffic rule and 0.29-0.32 above rate-matched random (all CIs exclude 0).

Spread across draws: Meet random forest F1 ranges 0.36-0.50 (draw 0 = 0.50, the highest), Teams 0.29-0.33,
Webex 0.29-0.38. Teams is stable across draws; Meet and Webex are not.

### 7.2 Meet: detailed tables for fold draw 0

299 calls, 48 onsets; commit `no-commit` (dirty); repeats 2.

Threshold = max event-F1 on the validation fold. One-to-one matching; duplicate alarms (extra alarms in the window of an already-credited onset) count as false in the main columns and are ignored in the last FA/h column.

| h (s) | method | warned | onsets | false alarms | precision | recall | F1 | FA/h | FA/h (dups ignored) | median lead (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | random | 9 | 48 | 142 | 0.06 [0.02, 0.10] | 0.19 [0.08, 0.33] | 0.09 [0.04, 0.15] | 69.4 | 69.4 | 5.00 |
| 1 | traffic_change | 25 | 48 | 183 | 0.12 [0.08, 0.17] | 0.52 [0.37, 0.69] | 0.20 [0.13, 0.26] | 89.5 | 86.1 | 5.00 |
| 1 | logreg | 23 | 48 | 111 | 0.17 [0.11, 0.24] | 0.48 [0.32, 0.66] | 0.25 [0.16, 0.34] | 54.3 | 52.3 | 5.00 |
| 1 | random_forest | 29 | 48 | 39 | 0.43 [0.31, 0.54] | 0.60 [0.47, 0.76] | 0.50 [0.39, 0.60] | 19.1 | 19.1 | 4.00 |
| 1 | hgb | 31 | 48 | 64 | 0.33 [0.23, 0.42] | 0.65 [0.49, 0.80] | 0.43 [0.33, 0.52] | 31.3 | 30.3 | 4.00 |
| 3 | random | 12 | 48 | 309 | 0.04 [0.02, 0.06] | 0.25 [0.14, 0.38] | 0.07 [0.03, 0.10] | 151.1 | 151.1 | 5.50 |
| 3 | traffic_change | 15 | 48 | 172 | 0.08 [0.04, 0.12] | 0.31 [0.18, 0.46] | 0.13 [0.07, 0.19] | 84.1 | 83.6 | 7.00 |
| 3 | logreg | 10 | 48 | 86 | 0.10 [0.05, 0.17] | 0.21 [0.09, 0.35] | 0.14 [0.06, 0.22] | 42.0 | 42.0 | 7.00 |
| 3 | random_forest | 22 | 48 | 74 | 0.23 [0.15, 0.31] | 0.46 [0.31, 0.59] | 0.31 [0.20, 0.39] | 36.2 | 36.2 | 7.00 |
| 3 | hgb | 22 | 48 | 115 | 0.16 [0.10, 0.23] | 0.46 [0.32, 0.60] | 0.24 [0.15, 0.32] | 56.2 | 56.2 | 6.50 |
| 5 | random | 16 | 48 | 568 | 0.03 [0.01, 0.04] | 0.33 [0.21, 0.47] | 0.05 [0.03, 0.07] | 277.7 | 277.7 | 7.00 |
| 5 | traffic_change | 15 | 48 | 177 | 0.08 [0.04, 0.12] | 0.31 [0.18, 0.47] | 0.12 [0.07, 0.18] | 86.5 | 86.5 | 8.00 |
| 5 | logreg | 12 | 48 | 142 | 0.08 [0.04, 0.12] | 0.25 [0.13, 0.39] | 0.12 [0.06, 0.18] | 69.4 | 69.4 | 7.00 |
| 5 | random_forest | 16 | 48 | 49 | 0.25 [0.14, 0.35] | 0.33 [0.20, 0.48] | 0.28 [0.17, 0.39] | 24.0 | 24.0 | 7.50 |
| 5 | hgb | 15 | 48 | 72 | 0.17 [0.10, 0.26] | 0.31 [0.19, 0.44] | 0.22 [0.13, 0.31] | 35.2 | 35.2 | 7.00 |

Random scores fired at each method's own alarm count (per fold, label-free), compared with that method at its validation threshold.

| h (s) | method | alarms | recall | rate-matched random recall | F1 | rate-matched random F1 | F1 difference |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | 208 | 0.52 [0.37, 0.69] | 0.23 [0.12, 0.35] | 0.20 [0.13, 0.26] | 0.09 [0.04, 0.13] | +0.11 [+0.05, +0.17] |
| 1 | logreg | 134 | 0.48 [0.32, 0.66] | 0.19 [0.08, 0.30] | 0.25 [0.16, 0.34] | 0.10 [0.04, 0.15] | +0.15 [+0.06, +0.24] |
| 1 | random_forest | 68 | 0.60 [0.47, 0.76] | 0.08 [0.02, 0.18] | 0.50 [0.39, 0.60] | 0.07 [0.02, 0.14] | +0.43 [+0.32, +0.53] |
| 1 | hgb | 95 | 0.65 [0.49, 0.80] | 0.08 [0.02, 0.18] | 0.43 [0.33, 0.52] | 0.06 [0.01, 0.11] | +0.38 [+0.27, +0.47] |
| 3 | traffic_change | 187 | 0.31 [0.18, 0.46] | 0.10 [0.02, 0.20] | 0.13 [0.07, 0.19] | 0.04 [0.01, 0.08] | +0.09 [+0.02, +0.15] |
| 3 | logreg | 96 | 0.21 [0.09, 0.35] | 0.10 [0.02, 0.20] | 0.14 [0.06, 0.22] | 0.07 [0.02, 0.13] | +0.07 [-0.02, +0.16] |
| 3 | random_forest | 96 | 0.46 [0.31, 0.59] | 0.08 [0.02, 0.18] | 0.31 [0.20, 0.39] | 0.06 [0.01, 0.11] | +0.25 [+0.13, +0.36] |
| 3 | hgb | 137 | 0.46 [0.32, 0.60] | 0.08 [0.02, 0.17] | 0.24 [0.15, 0.32] | 0.04 [0.01, 0.09] | +0.19 [+0.11, +0.28] |
| 5 | traffic_change | 192 | 0.31 [0.18, 0.47] | 0.10 [0.03, 0.20] | 0.12 [0.07, 0.18] | 0.04 [0.01, 0.08] | +0.08 [+0.02, +0.15] |
| 5 | logreg | 154 | 0.25 [0.13, 0.39] | 0.06 [0.00, 0.14] | 0.12 [0.06, 0.18] | 0.03 [0.00, 0.06] | +0.09 [+0.03, +0.16] |
| 5 | random_forest | 65 | 0.33 [0.20, 0.48] | 0.02 [0.00, 0.07] | 0.28 [0.17, 0.39] | 0.02 [0.00, 0.06] | +0.27 [+0.15, +0.38] |
| 5 | hgb | 87 | 0.31 [0.19, 0.44] | 0.02 [0.00, 0.07] | 0.22 [0.13, 0.31] | 0.01 [0.00, 0.05] | +0.21 [+0.11, +0.30] |

Paired differences between methods (same bootstrap resamples); a CI that excludes 0 means the data separate the two methods.

| h (s) | A - B | F1 difference | recall@5 FA/h difference | recall@10 FA/h difference | recall@20 FA/h difference |
|---|---|---|---|---|---|
| 1 | traffic_change - logreg | -0.06 [-0.13, +0.02] | -0.04 [-0.15, +0.00] | -0.10 [-0.26, -0.02] | -0.19 [-0.35, -0.08] |
| 1 | traffic_change - random_forest | -0.30 [-0.39, -0.22] | -0.29 [-0.43, -0.03] | -0.40 [-0.56, -0.20] | -0.58 [-0.74, -0.32] |
| 1 | traffic_change - hgb | -0.24 [-0.32, -0.15] | -0.08 [-0.28, +0.00] | -0.27 [-0.44, -0.09] | -0.35 [-0.74, -0.22] |
| 1 | logreg - random_forest | -0.25 [-0.35, -0.15] | -0.25 [-0.39, +0.04] | -0.29 [-0.47, -0.08] | -0.40 [-0.56, -0.12] |
| 1 | logreg - hgb | -0.18 [-0.27, -0.08] | -0.04 [-0.23, +0.11] | -0.17 [-0.33, +0.04] | -0.17 [-0.56, -0.02] |
| 1 | random_forest - hgb | +0.07 [-0.01, +0.15] | +0.21 [-0.03, +0.32] | +0.12 [-0.03, +0.30] | +0.23 [-0.16, +0.33] |
| 3 | traffic_change - logreg | -0.01 [-0.08, +0.06] | -0.06 [-0.15, +0.00] | -0.10 [-0.21, -0.02] | -0.15 [-0.26, -0.06] |
| 3 | traffic_change - random_forest | -0.18 [-0.27, -0.08] | -0.02 [-0.15, +0.00] | -0.12 [-0.30, -0.02] | -0.23 [-0.36, -0.12] |
| 3 | traffic_change - hgb | -0.11 [-0.18, -0.04] | -0.04 [-0.12, +0.00] | -0.10 [-0.21, +0.00] | -0.17 [-0.29, -0.06] |
| 3 | logreg - random_forest | -0.17 [-0.26, -0.07] | +0.04 [-0.11, +0.12] | -0.02 [-0.21, +0.10] | -0.08 [-0.22, +0.04] |
| 3 | logreg - hgb | -0.10 [-0.19, -0.00] | +0.02 [-0.09, +0.11] | +0.00 [-0.12, +0.13] | -0.02 [-0.16, +0.12] |
| 3 | random_forest - hgb | +0.07 [-0.01, +0.15] | -0.02 [-0.07, +0.09] | +0.02 [-0.06, +0.17] | +0.06 [-0.06, +0.19] |
| 5 | traffic_change - logreg | +0.01 [-0.05, +0.06] | -0.04 [-0.11, +0.00] | -0.06 [-0.13, +0.00] | -0.06 [-0.14, +0.00] |
| 5 | traffic_change - random_forest | -0.16 [-0.23, -0.07] | -0.02 [-0.10, +0.00] | -0.08 [-0.19, +0.00] | -0.15 [-0.40, -0.05] |
| 5 | traffic_change - hgb | -0.10 [-0.17, -0.02] | +0.00 [-0.09, +0.00] | -0.06 [-0.24, +0.00] | -0.25 [-0.36, -0.13] |
| 5 | logreg - random_forest | -0.16 [-0.25, -0.07] | +0.02 [-0.08, +0.08] | -0.02 [-0.13, +0.07] | -0.08 [-0.33, +0.02] |
| 5 | logreg - hgb | -0.10 [-0.18, -0.02] | +0.04 [-0.06, +0.10] | +0.00 [-0.19, +0.07] | -0.19 [-0.30, -0.05] |
| 5 | random_forest - hgb | +0.06 [-0.02, +0.15] | +0.02 [-0.03, +0.09] | +0.02 [-0.12, +0.09] | -0.10 [-0.19, +0.13] |

Recall at a fixed false-alarm rate, read off the pooled out-of-fold score curve (threshold-free; not a deployable operating point).

| h (s) | method | recall @ 5 FA/h | recall @ 10 FA/h | recall @ 20 FA/h |
|---|---|---|---|---|
| 1 | random | 0.02 [0.00, 0.09] | 0.06 [0.00, 0.14] | 0.08 [0.02, 0.18] |
| 1 | traffic_change | 0.00 [0.00, 0.00] (vs random -0.02 [-0.09, +0.00]) | 0.00 [0.00, 0.00] (vs random -0.06 [-0.14, +0.00]) | 0.00 [0.00, 0.00] (vs random -0.08 [-0.18, -0.02]) |
| 1 | logreg | 0.04 [0.00, 0.15] (vs random +0.02 [-0.06, +0.15]) | 0.10 [0.02, 0.26] (vs random +0.04 [-0.07, +0.22]) | 0.19 [0.08, 0.35] (vs random +0.10 [-0.03, +0.28]) |
| 1 | random_forest | 0.29 [0.03, 0.43] (vs random +0.27 [+0.00, +0.41]) | 0.40 [0.20, 0.56] (vs random +0.33 [+0.13, +0.51]) | 0.58 [0.33, 0.74] (vs random +0.50 [+0.24, +0.67]) |
| 1 | hgb | 0.08 [0.00, 0.28] (vs random +0.06 [-0.05, +0.26]) | 0.27 [0.09, 0.44] (vs random +0.21 [+0.02, +0.38]) | 0.35 [0.22, 0.74] (vs random +0.27 [+0.14, +0.67]) |
| 3 | random | 0.02 [0.00, 0.08] | 0.04 [0.00, 0.11] | 0.06 [0.00, 0.14] |
| 3 | traffic_change | 0.00 [0.00, 0.00] (vs random -0.02 [-0.08, +0.00]) | 0.00 [0.00, 0.00] (vs random -0.04 [-0.11, +0.00]) | 0.00 [0.00, 0.00] (vs random -0.06 [-0.14, +0.00]) |
| 3 | logreg | 0.06 [0.00, 0.15] (vs random +0.04 [-0.06, +0.15]) | 0.10 [0.02, 0.21] (vs random +0.06 [-0.05, +0.18]) | 0.15 [0.06, 0.26] (vs random +0.08 [-0.05, +0.21]) |
| 3 | random_forest | 0.02 [0.00, 0.15] (vs random +0.00 [-0.06, +0.14]) | 0.12 [0.02, 0.30] (vs random +0.08 [-0.04, +0.27]) | 0.23 [0.12, 0.36] (vs random +0.17 [+0.04, +0.31]) |
| 3 | hgb | 0.04 [0.00, 0.12] (vs random +0.02 [-0.06, +0.11]) | 0.10 [0.00, 0.21] (vs random +0.06 [-0.06, +0.19]) | 0.17 [0.06, 0.29] (vs random +0.10 [-0.04, +0.24]) |
| 5 | random | 0.00 [0.00, 0.04] | 0.02 [0.00, 0.07] | 0.02 [0.00, 0.07] |
| 5 | traffic_change | 0.00 [0.00, 0.00] (vs random +0.00 [-0.04, +0.00]) | 0.00 [0.00, 0.00] (vs random -0.02 [-0.07, +0.00]) | 0.00 [0.00, 0.00] (vs random -0.02 [-0.07, +0.00]) |
| 5 | logreg | 0.04 [0.00, 0.11] (vs random +0.04 [-0.00, +0.11]) | 0.06 [0.00, 0.13] (vs random +0.04 [-0.04, +0.13]) | 0.06 [0.00, 0.14] (vs random +0.04 [-0.04, +0.13]) |
| 5 | random_forest | 0.02 [0.00, 0.10] (vs random +0.02 [-0.02, +0.10]) | 0.08 [0.00, 0.19] (vs random +0.06 [-0.02, +0.19]) | 0.15 [0.05, 0.40] (vs random +0.12 [+0.02, +0.39]) |
| 5 | hgb | 0.00 [0.00, 0.09] (vs random +0.00 [-0.02, +0.09]) | 0.06 [0.00, 0.24] (vs random +0.04 [-0.03, +0.23]) | 0.25 [0.13, 0.36] (vs random +0.23 [+0.09, +0.35]) |

Draw 0 is the highest of the five draws for random forest (0.50 against a mean of 0.45); its CIs are for this
draw only. Operating curves: `results/cv_in_lab_meet_shift1_curves.png`.

### 7.3 Teams: detailed tables for fold draw 0

291 calls, 125 onsets; commit `no-commit` (dirty); repeats 2.

Threshold = max event-F1 on the validation fold. One-to-one matching; duplicate alarms (extra alarms in the window of an already-credited onset) count as false in the main columns and are ignored in the last FA/h column.

| h (s) | method | warned | onsets | false alarms | precision | recall | F1 | FA/h | FA/h (dups ignored) | median lead (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | random | 64 | 125 | 884 | 0.07 [0.05, 0.09] | 0.51 [0.42, 0.61] | 0.12 [0.09, 0.15] | 275.0 | 272.8 | 5.00 |
| 1 | traffic_change | 66 | 125 | 340 | 0.16 [0.13, 0.20] | 0.53 [0.44, 0.61] | 0.25 [0.20, 0.30] | 105.8 | 103.0 | 5.00 |
| 1 | logreg | 58 | 125 | 267 | 0.18 [0.13, 0.23] | 0.46 [0.37, 0.56] | 0.26 [0.20, 0.31] | 83.1 | 79.0 | 5.00 |
| 1 | random_forest | 56 | 125 | 154 | 0.27 [0.21, 0.33] | 0.45 [0.35, 0.54] | 0.33 [0.27, 0.39] | 47.9 | 44.8 | 5.00 |
| 1 | hgb | 46 | 125 | 125 | 0.27 [0.21, 0.33] | 0.37 [0.28, 0.46] | 0.31 [0.25, 0.37] | 38.9 | 37.3 | 5.00 |
| 3 | random | 46 | 125 | 691 | 0.06 [0.04, 0.08] | 0.37 [0.27, 0.46] | 0.11 [0.08, 0.14] | 214.9 | 214.3 | 7.00 |
| 3 | traffic_change | 51 | 125 | 368 | 0.12 [0.09, 0.15] | 0.41 [0.34, 0.49] | 0.19 [0.15, 0.23] | 114.5 | 112.9 | 6.00 |
| 3 | logreg | 53 | 125 | 262 | 0.17 [0.12, 0.21] | 0.42 [0.33, 0.51] | 0.24 [0.18, 0.29] | 81.5 | 80.3 | 6.00 |
| 3 | random_forest | 44 | 125 | 178 | 0.20 [0.15, 0.25] | 0.35 [0.27, 0.44] | 0.25 [0.20, 0.31] | 55.4 | 54.7 | 6.00 |
| 3 | hgb | 47 | 125 | 258 | 0.15 [0.11, 0.19] | 0.38 [0.29, 0.46] | 0.22 [0.17, 0.27] | 80.3 | 77.8 | 7.00 |
| 5 | random | 55 | 125 | 1066 | 0.05 [0.04, 0.06] | 0.44 [0.35, 0.53] | 0.09 [0.06, 0.11] | 331.6 | 331.6 | 7.00 |
| 5 | traffic_change | 39 | 125 | 347 | 0.10 [0.07, 0.13] | 0.31 [0.24, 0.38] | 0.15 [0.11, 0.19] | 107.9 | 107.9 | 7.00 |
| 5 | logreg | 43 | 125 | 247 | 0.15 [0.11, 0.19] | 0.34 [0.26, 0.43] | 0.21 [0.16, 0.25] | 76.8 | 76.8 | 8.00 |
| 5 | random_forest | 45 | 125 | 271 | 0.14 [0.10, 0.18] | 0.36 [0.28, 0.45] | 0.20 [0.15, 0.25] | 84.3 | 84.3 | 8.00 |
| 5 | hgb | 41 | 125 | 277 | 0.13 [0.09, 0.17] | 0.33 [0.24, 0.42] | 0.19 [0.14, 0.23] | 86.2 | 86.2 | 8.00 |

Random scores fired at each method's own alarm count (per fold, label-free), compared with that method at its validation threshold.

| h (s) | method | alarms | recall | rate-matched random recall | F1 | rate-matched random F1 | F1 difference |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | 406 | 0.53 [0.44, 0.61] | 0.22 [0.15, 0.30] | 0.25 [0.20, 0.30] | 0.10 [0.07, 0.14] | +0.15 [+0.09, +0.20] |
| 1 | logreg | 325 | 0.46 [0.37, 0.56] | 0.18 [0.11, 0.25] | 0.26 [0.20, 0.31] | 0.10 [0.06, 0.14] | +0.16 [+0.10, +0.22] |
| 1 | random_forest | 210 | 0.45 [0.35, 0.54] | 0.11 [0.06, 0.18] | 0.33 [0.27, 0.39] | 0.08 [0.04, 0.13] | +0.25 [+0.17, +0.32] |
| 1 | hgb | 171 | 0.37 [0.28, 0.46] | 0.11 [0.06, 0.18] | 0.31 [0.25, 0.37] | 0.09 [0.05, 0.15] | +0.22 [+0.14, +0.29] |
| 3 | traffic_change | 419 | 0.41 [0.34, 0.49] | 0.22 [0.15, 0.30] | 0.19 [0.15, 0.23] | 0.10 [0.07, 0.14] | +0.09 [+0.05, +0.13] |
| 3 | logreg | 315 | 0.42 [0.33, 0.51] | 0.17 [0.11, 0.25] | 0.24 [0.18, 0.29] | 0.10 [0.06, 0.14] | +0.15 [+0.08, +0.21] |
| 3 | random_forest | 222 | 0.35 [0.27, 0.44] | 0.12 [0.07, 0.19] | 0.25 [0.20, 0.31] | 0.09 [0.05, 0.14] | +0.17 [+0.10, +0.23] |
| 3 | hgb | 305 | 0.38 [0.29, 0.46] | 0.18 [0.12, 0.25] | 0.22 [0.17, 0.27] | 0.10 [0.07, 0.15] | +0.12 [+0.06, +0.17] |
| 5 | traffic_change | 386 | 0.31 [0.24, 0.38] | 0.14 [0.07, 0.21] | 0.15 [0.11, 0.19] | 0.07 [0.04, 0.10] | +0.09 [+0.04, +0.13] |
| 5 | logreg | 290 | 0.34 [0.26, 0.43] | 0.12 [0.07, 0.19] | 0.21 [0.16, 0.25] | 0.07 [0.04, 0.11] | +0.13 [+0.07, +0.19] |
| 5 | random_forest | 316 | 0.36 [0.28, 0.45] | 0.11 [0.06, 0.17] | 0.20 [0.15, 0.25] | 0.06 [0.03, 0.10] | +0.14 [+0.09, +0.19] |
| 5 | hgb | 318 | 0.33 [0.24, 0.42] | 0.12 [0.06, 0.18] | 0.19 [0.14, 0.23] | 0.07 [0.03, 0.10] | +0.12 [+0.06, +0.17] |

Paired differences between methods (same bootstrap resamples); a CI that excludes 0 means the data separate the two methods.

| h (s) | A - B | F1 difference | recall@5 FA/h difference | recall@10 FA/h difference | recall@20 FA/h difference |
|---|---|---|---|---|---|
| 1 | traffic_change - logreg | -0.01 [-0.06, +0.04] | +0.00 [-0.04, +0.03] | +0.01 [-0.04, +0.05] | +0.03 [-0.06, +0.09] |
| 1 | traffic_change - random_forest | -0.09 [-0.14, -0.03] | -0.06 [-0.14, +0.00] | -0.09 [-0.19, -0.02] | -0.06 [-0.20, +0.01] |
| 1 | traffic_change - hgb | -0.06 [-0.13, -0.00] | -0.03 [-0.13, +0.02] | -0.12 [-0.24, -0.04] | -0.12 [-0.24, -0.05] |
| 1 | logreg - random_forest | -0.08 [-0.13, -0.02] | -0.06 [-0.14, +0.01] | -0.10 [-0.19, -0.03] | -0.10 [-0.21, -0.02] |
| 1 | logreg - hgb | -0.05 [-0.11, -0.00] | -0.03 [-0.12, +0.02] | -0.13 [-0.23, -0.05] | -0.15 [-0.25, -0.07] |
| 1 | random_forest - hgb | +0.02 [-0.03, +0.07] | +0.02 [-0.05, +0.09] | -0.03 [-0.11, +0.05] | -0.06 [-0.13, +0.06] |
| 3 | traffic_change - logreg | -0.05 [-0.11, -0.00] | -0.02 [-0.05, +0.03] | +0.00 [-0.04, +0.04] | +0.04 [-0.02, +0.09] |
| 3 | traffic_change - random_forest | -0.07 [-0.12, -0.01] | -0.01 [-0.07, +0.03] | -0.06 [-0.17, +0.01] | -0.09 [-0.17, -0.01] |
| 3 | traffic_change - hgb | -0.03 [-0.08, +0.02] | -0.01 [-0.07, +0.03] | -0.05 [-0.14, +0.03] | -0.08 [-0.17, -0.01] |
| 3 | logreg - random_forest | -0.01 [-0.07, +0.05] | +0.01 [-0.06, +0.05] | -0.06 [-0.16, +0.01] | -0.13 [-0.20, -0.05] |
| 3 | logreg - hgb | +0.02 [-0.03, +0.08] | +0.01 [-0.06, +0.04] | -0.05 [-0.14, +0.02] | -0.12 [-0.19, -0.05] |
| 3 | random_forest - hgb | +0.03 [-0.00, +0.07] | +0.00 [-0.05, +0.05] | +0.01 [-0.07, +0.10] | +0.01 [-0.05, +0.06] |
| 5 | traffic_change - logreg | -0.05 [-0.10, -0.00] | -0.01 [-0.05, +0.03] | +0.00 [-0.04, +0.02] | +0.02 [-0.04, +0.06] |
| 5 | traffic_change - random_forest | -0.05 [-0.10, +0.00] | -0.02 [-0.09, +0.02] | -0.06 [-0.13, +0.00] | -0.08 [-0.16, -0.01] |
| 5 | traffic_change - hgb | -0.03 [-0.08, +0.02] | -0.01 [-0.06, +0.03] | -0.04 [-0.10, +0.02] | -0.06 [-0.14, +0.00] |
| 5 | logreg - random_forest | +0.00 [-0.05, +0.06] | -0.01 [-0.09, +0.03] | -0.06 [-0.12, +0.01] | -0.10 [-0.16, -0.03] |
| 5 | logreg - hgb | +0.02 [-0.04, +0.08] | +0.00 [-0.05, +0.04] | -0.04 [-0.08, +0.02] | -0.08 [-0.14, -0.02] |
| 5 | random_forest - hgb | +0.02 [-0.03, +0.07] | +0.01 [-0.04, +0.08] | +0.02 [-0.03, +0.09] | +0.02 [-0.05, +0.07] |

Recall at a fixed false-alarm rate, read off the pooled out-of-fold score curve (threshold-free; not a deployable operating point).

| h (s) | method | recall @ 5 FA/h | recall @ 10 FA/h | recall @ 20 FA/h |
|---|---|---|---|---|
| 1 | random | 0.01 [0.00, 0.04] | 0.02 [0.00, 0.05] | 0.04 [0.00, 0.08] |
| 1 | traffic_change | 0.02 [0.00, 0.05] (vs random +0.02 [-0.03, +0.05]) | 0.05 [0.01, 0.09] (vs random +0.03 [-0.02, +0.08]) | 0.11 [0.04, 0.16] (vs random +0.07 [-0.02, +0.14]) |
| 1 | logreg | 0.02 [0.00, 0.06] (vs random +0.02 [-0.02, +0.05]) | 0.04 [0.01, 0.08] (vs random +0.02 [-0.03, +0.07]) | 0.08 [0.04, 0.14] (vs random +0.04 [-0.02, +0.11]) |
| 1 | random_forest | 0.08 [0.03, 0.16] (vs random +0.07 [+0.01, +0.15]) | 0.14 [0.08, 0.22] (vs random +0.12 [+0.05, +0.21]) | 0.18 [0.12, 0.29] (vs random +0.14 [+0.06, +0.26]) |
| 1 | hgb | 0.06 [0.02, 0.14] (vs random +0.05 [+0.00, +0.14]) | 0.17 [0.09, 0.27] (vs random +0.15 [+0.07, +0.26]) | 0.23 [0.17, 0.31] (vs random +0.19 [+0.11, +0.29]) |
| 3 | random | 0.01 [0.00, 0.04] | 0.02 [0.00, 0.05] | 0.04 [0.00, 0.08] |
| 3 | traffic_change | 0.02 [0.00, 0.05] (vs random +0.02 [-0.03, +0.05]) | 0.04 [0.01, 0.08] (vs random +0.02 [-0.03, +0.07]) | 0.08 [0.03, 0.13] (vs random +0.04 [-0.03, +0.11]) |
| 3 | logreg | 0.04 [0.00, 0.07] (vs random +0.03 [-0.02, +0.06]) | 0.04 [0.01, 0.08] (vs random +0.02 [-0.02, +0.07]) | 0.04 [0.02, 0.08] (vs random +0.00 [-0.05, +0.06]) |
| 3 | random_forest | 0.03 [0.01, 0.09] (vs random +0.02 [-0.01, +0.08]) | 0.10 [0.04, 0.20] (vs random +0.08 [+0.01, +0.19]) | 0.17 [0.11, 0.23] (vs random +0.13 [+0.06, +0.20]) |
| 3 | hgb | 0.03 [0.01, 0.08] (vs random +0.02 [-0.01, +0.08]) | 0.09 [0.03, 0.17] (vs random +0.07 [+0.00, +0.16]) | 0.16 [0.10, 0.23] (vs random +0.12 [+0.06, +0.20]) |
| 5 | random | 0.01 [0.00, 0.04] | 0.02 [0.00, 0.05] | 0.03 [0.00, 0.07] |
| 5 | traffic_change | 0.02 [0.00, 0.05] (vs random +0.02 [-0.03, +0.05]) | 0.03 [0.00, 0.07] (vs random +0.02 [-0.03, +0.05]) | 0.06 [0.02, 0.11] (vs random +0.03 [-0.03, +0.10]) |
| 5 | logreg | 0.03 [0.00, 0.06] (vs random +0.02 [-0.02, +0.06]) | 0.03 [0.01, 0.07] (vs random +0.02 [-0.02, +0.06]) | 0.05 [0.02, 0.09] (vs random +0.02 [-0.03, +0.07]) |
| 5 | random_forest | 0.04 [0.01, 0.11] (vs random +0.03 [-0.01, +0.10]) | 0.10 [0.04, 0.15] (vs random +0.08 [+0.01, +0.14]) | 0.14 [0.08, 0.20] (vs random +0.11 [+0.03, +0.18]) |
| 5 | hgb | 0.03 [0.00, 0.07] (vs random +0.02 [-0.02, +0.06]) | 0.07 [0.03, 0.11] (vs random +0.06 [+0.00, +0.10]) | 0.13 [0.08, 0.18] (vs random +0.10 [+0.03, +0.17]) |

Every method needs 39-106 false alarms/hour at its F1-optimal threshold in this draw (five-draw means 42-96).

### 7.4 Webex: detailed tables for fold draw 0

299 calls, 27 onsets; commit `no-commit` (dirty); repeats 2.

Threshold = max event-F1 on the validation fold. One-to-one matching; duplicate alarms (extra alarms in the window of an already-credited onset) count as false in the main columns and are ignored in the last FA/h column.

| h (s) | method | warned | onsets | false alarms | precision | recall | F1 | FA/h | FA/h (dups ignored) | median lead (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | random | 10 | 27 | 437 | 0.02 [0.01, 0.04] | 0.37 [0.20, 0.56] | 0.04 [0.02, 0.07] | 143.4 | 143.4 | 5.00 |
| 1 | traffic_change | 17 | 27 | 329 | 0.05 [0.03, 0.07] | 0.63 [0.43, 0.82] | 0.09 [0.05, 0.14] | 108.0 | 107.3 | 6.00 |
| 1 | logreg | 16 | 27 | 64 | 0.20 [0.13, 0.29] | 0.59 [0.38, 0.84] | 0.30 [0.20, 0.41] | 21.0 | 18.7 | 6.50 |
| 1 | random_forest | 20 | 27 | 85 | 0.19 [0.13, 0.26] | 0.74 [0.52, 0.94] | 0.30 [0.21, 0.39] | 27.9 | 24.9 | 6.00 |
| 1 | hgb | 17 | 27 | 72 | 0.19 [0.12, 0.27] | 0.63 [0.42, 0.83] | 0.29 [0.20, 0.39] | 23.6 | 21.3 | 6.00 |
| 3 | random | 3 | 27 | 260 | 0.01 [0.00, 0.03] | 0.11 [0.00, 0.23] | 0.02 [0.00, 0.04] | 85.3 | 85.3 | 5.00 |
| 3 | traffic_change | 13 | 27 | 277 | 0.04 [0.02, 0.07] | 0.48 [0.30, 0.70] | 0.08 [0.04, 0.13] | 90.9 | 90.9 | 6.00 |
| 3 | logreg | 18 | 27 | 64 | 0.22 [0.15, 0.30] | 0.67 [0.43, 0.90] | 0.33 [0.24, 0.44] | 21.0 | 20.4 | 8.00 |
| 3 | random_forest | 17 | 27 | 74 | 0.19 [0.12, 0.27] | 0.63 [0.43, 0.83] | 0.29 [0.20, 0.39] | 24.3 | 23.3 | 6.00 |
| 3 | hgb | 14 | 27 | 43 | 0.25 [0.16, 0.34] | 0.52 [0.33, 0.74] | 0.33 [0.23, 0.44] | 14.1 | 13.8 | 7.50 |
| 5 | random | 4 | 27 | 380 | 0.01 [0.00, 0.02] | 0.15 [0.03, 0.29] | 0.02 [0.00, 0.04] | 124.7 | 124.7 | 7.00 |
| 5 | traffic_change | 9 | 27 | 372 | 0.02 [0.01, 0.04] | 0.33 [0.16, 0.56] | 0.04 [0.02, 0.07] | 122.1 | 122.1 | 8.00 |
| 5 | logreg | 9 | 27 | 59 | 0.13 [0.07, 0.19] | 0.33 [0.16, 0.56] | 0.19 [0.10, 0.27] | 19.4 | 19.4 | 8.00 |
| 5 | random_forest | 16 | 27 | 80 | 0.17 [0.12, 0.22] | 0.59 [0.41, 0.82] | 0.26 [0.20, 0.33] | 26.3 | 26.3 | 7.00 |
| 5 | hgb | 15 | 27 | 80 | 0.16 [0.10, 0.22] | 0.56 [0.35, 0.83] | 0.25 [0.16, 0.33] | 26.3 | 26.3 | 6.00 |

Random scores fired at each method's own alarm count (per fold, label-free), compared with that method at its validation threshold.

| h (s) | method | alarms | recall | rate-matched random recall | F1 | rate-matched random F1 | F1 difference |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | 346 | 0.63 [0.43, 0.82] | 0.19 [0.05, 0.32] | 0.09 [0.05, 0.14] | 0.03 [0.01, 0.05] | +0.06 [+0.03, +0.10] |
| 1 | logreg | 80 | 0.59 [0.38, 0.84] | 0.00 [0.00, 0.00] | 0.30 [0.20, 0.41] | 0.00 [0.00, 0.00] | +0.30 [+0.20, +0.41] |
| 1 | random_forest | 105 | 0.74 [0.52, 0.94] | 0.04 [0.00, 0.12] | 0.30 [0.21, 0.39] | 0.02 [0.00, 0.05] | +0.29 [+0.20, +0.38] |
| 1 | hgb | 89 | 0.63 [0.42, 0.83] | 0.00 [0.00, 0.00] | 0.29 [0.20, 0.39] | 0.00 [0.00, 0.00] | +0.29 [+0.20, +0.39] |
| 3 | traffic_change | 290 | 0.48 [0.30, 0.70] | 0.11 [0.00, 0.23] | 0.08 [0.04, 0.13] | 0.02 [0.00, 0.04] | +0.06 [+0.03, +0.10] |
| 3 | logreg | 82 | 0.67 [0.43, 0.90] | 0.00 [0.00, 0.00] | 0.33 [0.24, 0.44] | 0.00 [0.00, 0.00] | +0.33 [+0.24, +0.44] |
| 3 | random_forest | 91 | 0.63 [0.43, 0.83] | 0.04 [0.00, 0.12] | 0.29 [0.20, 0.39] | 0.02 [0.00, 0.06] | +0.27 [+0.18, +0.37] |
| 3 | hgb | 57 | 0.52 [0.33, 0.74] | 0.00 [0.00, 0.00] | 0.33 [0.23, 0.44] | 0.00 [0.00, 0.00] | +0.33 [+0.23, +0.44] |
| 5 | traffic_change | 381 | 0.33 [0.16, 0.56] | 0.22 [0.07, 0.39] | 0.04 [0.02, 0.07] | 0.03 [0.01, 0.05] | +0.01 [-0.01, +0.04] |
| 5 | logreg | 68 | 0.33 [0.16, 0.56] | 0.00 [0.00, 0.00] | 0.19 [0.10, 0.27] | 0.00 [0.00, 0.00] | +0.19 [+0.10, +0.27] |
| 5 | random_forest | 96 | 0.59 [0.41, 0.82] | 0.00 [0.00, 0.00] | 0.26 [0.20, 0.33] | 0.00 [0.00, 0.00] | +0.26 [+0.20, +0.33] |
| 5 | hgb | 95 | 0.56 [0.35, 0.83] | 0.07 [0.00, 0.18] | 0.25 [0.16, 0.33] | 0.03 [0.00, 0.08] | +0.21 [+0.13, +0.31] |

Paired differences between methods (same bootstrap resamples); a CI that excludes 0 means the data separate the two methods.

| h (s) | A - B | F1 difference | recall@5 FA/h difference | recall@10 FA/h difference | recall@20 FA/h difference |
|---|---|---|---|---|---|
| 1 | traffic_change - logreg | -0.21 [-0.31, -0.12] | -0.15 [-0.38, -0.04] | -0.37 [-0.57, -0.14] | -0.63 [-0.92, -0.26] |
| 1 | traffic_change - random_forest | -0.21 [-0.29, -0.14] | -0.26 [-0.50, -0.04] | -0.41 [-0.64, -0.24] | -0.56 [-0.85, -0.40] |
| 1 | traffic_change - hgb | -0.20 [-0.29, -0.12] | -0.33 [-0.57, -0.07] | -0.52 [-0.71, -0.33] | -0.56 [-0.95, -0.45] |
| 1 | logreg - random_forest | -0.00 [-0.10, +0.10] | -0.11 [-0.32, +0.16] | -0.04 [-0.32, +0.15] | +0.07 [-0.32, +0.28] |
| 1 | logreg - hgb | +0.01 [-0.07, +0.11] | -0.19 [-0.38, +0.12] | -0.15 [-0.42, +0.08] | +0.07 [-0.39, +0.26] |
| 1 | random_forest - hgb | +0.01 [-0.05, +0.07] | -0.07 [-0.30, +0.15] | -0.11 [-0.25, +0.11] | +0.00 [-0.35, +0.16] |
| 3 | traffic_change - logreg | -0.25 [-0.34, -0.16] | -0.22 [-0.37, -0.06] | -0.22 [-0.46, -0.11] | -0.63 [-0.85, -0.25] |
| 3 | traffic_change - random_forest | -0.21 [-0.30, -0.12] | -0.15 [-0.44, -0.05] | -0.37 [-0.57, -0.18] | -0.52 [-0.84, -0.29] |
| 3 | traffic_change - hgb | -0.25 [-0.36, -0.16] | -0.26 [-0.50, -0.12] | -0.37 [-0.57, -0.19] | -0.41 [-0.74, -0.26] |
| 3 | logreg - random_forest | +0.04 [-0.06, +0.15] | +0.07 [-0.21, +0.22] | -0.15 [-0.29, +0.11] | +0.11 [-0.28, +0.30] |
| 3 | logreg - hgb | -0.00 [-0.15, +0.13] | -0.04 [-0.29, +0.11] | -0.15 [-0.32, +0.10] | +0.22 [-0.20, +0.42] |
| 3 | random_forest - hgb | -0.05 [-0.19, +0.08] | -0.11 [-0.28, +0.08] | +0.00 [-0.17, +0.12] | +0.11 [-0.12, +0.36] |
| 5 | traffic_change - logreg | -0.15 [-0.23, -0.05] | -0.19 [-0.33, -0.04] | -0.19 [-0.36, -0.06] | -0.22 [-0.72, -0.11] |
| 5 | traffic_change - random_forest | -0.22 [-0.28, -0.15] | -0.11 [-0.24, +0.00] | -0.15 [-0.39, -0.04] | -0.44 [-0.78, -0.16] |
| 5 | traffic_change - hgb | -0.20 [-0.28, -0.14] | +0.00 [-0.24, +0.00] | -0.15 [-0.35, -0.03] | -0.19 [-0.63, -0.10] |
| 5 | logreg - random_forest | -0.07 [-0.17, +0.02] | +0.07 [-0.11, +0.27] | +0.04 [-0.21, +0.19] | -0.22 [-0.38, +0.25] |
| 5 | logreg - hgb | -0.06 [-0.17, +0.05] | +0.19 [-0.06, +0.31] | +0.04 [-0.12, +0.20] | +0.04 [-0.21, +0.41] |
| 5 | random_forest - hgb | +0.01 [-0.05, +0.08] | +0.11 [-0.12, +0.21] | +0.00 [-0.17, +0.20] | +0.26 [-0.12, +0.39] |

Recall at a fixed false-alarm rate, read off the pooled out-of-fold score curve (threshold-free; not a deployable operating point).

| h (s) | method | recall @ 5 FA/h | recall @ 10 FA/h | recall @ 20 FA/h |
|---|---|---|---|---|
| 1 | random | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 1 | traffic_change | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) |
| 1 | logreg | 0.15 [0.04, 0.38] (vs random +0.15 [+0.04, +0.38]) | 0.37 [0.14, 0.57] (vs random +0.37 [+0.14, +0.57]) | 0.63 [0.26, 0.92] (vs random +0.63 [+0.26, +0.92]) |
| 1 | random_forest | 0.26 [0.04, 0.50] (vs random +0.26 [+0.04, +0.50]) | 0.41 [0.24, 0.64] (vs random +0.41 [+0.24, +0.64]) | 0.56 [0.40, 0.85] (vs random +0.56 [+0.40, +0.85]) |
| 1 | hgb | 0.33 [0.07, 0.57] (vs random +0.33 [+0.07, +0.57]) | 0.52 [0.33, 0.71] (vs random +0.52 [+0.33, +0.71]) | 0.56 [0.45, 0.95] (vs random +0.56 [+0.45, +0.95]) |
| 3 | random | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 3 | traffic_change | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) |
| 3 | logreg | 0.22 [0.06, 0.37] (vs random +0.22 [+0.06, +0.37]) | 0.22 [0.11, 0.46] (vs random +0.22 [+0.11, +0.46]) | 0.63 [0.25, 0.85] (vs random +0.63 [+0.25, +0.85]) |
| 3 | random_forest | 0.15 [0.05, 0.44] (vs random +0.15 [+0.05, +0.44]) | 0.37 [0.18, 0.57] (vs random +0.37 [+0.18, +0.57]) | 0.52 [0.29, 0.84] (vs random +0.52 [+0.29, +0.84]) |
| 3 | hgb | 0.26 [0.12, 0.50] (vs random +0.26 [+0.12, +0.50]) | 0.37 [0.19, 0.57] (vs random +0.37 [+0.19, +0.57]) | 0.41 [0.26, 0.74] (vs random +0.41 [+0.26, +0.74]) |
| 5 | random | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 5 | traffic_change | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) |
| 5 | logreg | 0.19 [0.04, 0.33] (vs random +0.19 [+0.04, +0.33]) | 0.19 [0.06, 0.36] (vs random +0.19 [+0.06, +0.36]) | 0.22 [0.11, 0.72] (vs random +0.22 [+0.11, +0.72]) |
| 5 | random_forest | 0.11 [0.00, 0.24] (vs random +0.11 [+0.00, +0.24]) | 0.15 [0.04, 0.39] (vs random +0.15 [+0.04, +0.39]) | 0.44 [0.16, 0.78] (vs random +0.44 [+0.16, +0.78]) |
| 5 | hgb | 0.00 [0.00, 0.24] (vs random +0.00 [+0.00, +0.24]) | 0.15 [0.03, 0.35] (vs random +0.15 [+0.03, +0.35]) | 0.19 [0.10, 0.63] (vs random +0.19 [+0.10, +0.63]) |

With 27 onsets the CIs are wide. The traffic rule recalls nothing at 20 false alarms/hour: all 40 of its largest
byte-rate drops are in calls without an onset (section 7.9).

### 7.5 Warning budget: lead time against random alarms at the same alarm count

For each method and threshold rule, the share of *all* onsets warned at least x seconds ahead (h = 1 model),
as mean (range across five draws) [95% CI of the mean], with random scores fired at the same number of alarms
in each test fold in parentheses (five-draw mean). Computed by `21_multi_draw.py` on the same runs as section 7.1.

F1-optimal threshold (`valF1`):

| app | method | FA/h: mean (range) | warned >= 1 s: mean (range) [CI] (random) | >= 2 s | >= 3 s | >= 5 s |
|---|---|---|---|---|---|---|
| meet | random_forest | 20.3 (12.7-24.9) | 0.53 (0.46-0.60) [0.41, 0.67] (0.05) | 0.38 (0.33-0.44) [0.26, 0.51] (0.04) | 0.30 (0.25-0.38) [0.18, 0.42] (0.04) | 0.22 (0.21-0.25) [0.12, 0.34] (0.02) |
| meet | hgb | 30.5 (21.5-37.6) | 0.57 (0.48-0.65) [0.45, 0.70] (0.07) | 0.44 (0.33-0.52) [0.32, 0.56] (0.07) | 0.35 (0.27-0.44) [0.24, 0.48] (0.05) | 0.25 (0.19-0.29) [0.15, 0.37] (0.03) |
| meet | logreg | 41.1 (20.5-56.7) | 0.46 (0.33-0.54) [0.34, 0.60] (0.10) | 0.41 (0.25-0.48) [0.29, 0.54] (0.09) | 0.31 (0.17-0.38) [0.20, 0.43] (0.08) | 0.21 (0.10-0.27) [0.12, 0.31] (0.06) |
| meet | traffic_change | 90.7 (85.6-102.7) | 0.50 (0.46-0.52) [0.37, 0.66] (0.18) | 0.42 (0.40-0.46) [0.29, 0.57] (0.16) | 0.33 (0.29-0.35) [0.20, 0.45] (0.16) | 0.27 (0.23-0.31) [0.16, 0.39] (0.10) |
| teams | random_forest | 53.6 (43.9-74.7) | 0.45 (0.37-0.54) [0.38, 0.53] (0.14) | 0.41 (0.34-0.50) [0.34, 0.48] (0.13) | 0.36 (0.30-0.42) [0.28, 0.43] (0.12) | 0.26 (0.19-0.31) [0.19, 0.33] (0.09) |
| teams | hgb | 42.2 (28.3-65.6) | 0.39 (0.34-0.46) [0.33, 0.46] (0.12) | 0.35 (0.30-0.42) [0.29, 0.42] (0.11) | 0.29 (0.25-0.35) [0.23, 0.36] (0.10) | 0.20 (0.14-0.27) [0.15, 0.26] (0.08) |
| teams | logreg | 91.0 (82.1-109.2) | 0.53 (0.46-0.62) [0.46, 0.61] (0.22) | 0.47 (0.43-0.55) [0.40, 0.55] (0.20) | 0.42 (0.37-0.51) [0.36, 0.50] (0.18) | 0.33 (0.29-0.39) [0.26, 0.40] (0.13) |
| teams | traffic_change | 95.7 (81.8-109.8) | 0.49 (0.46-0.53) [0.41, 0.56] (0.21) | 0.42 (0.40-0.45) [0.35, 0.49] (0.20) | 0.37 (0.34-0.40) [0.30, 0.43] (0.18) | 0.26 (0.22-0.31) [0.19, 0.33] (0.13) |
| webex | random_forest | 19.9 (9.2-27.9) | 0.61 (0.48-0.74) [0.43, 0.78] (0.04) | 0.59 (0.44-0.74) [0.42, 0.77] (0.04) | 0.57 (0.41-0.70) [0.40, 0.76] (0.04) | 0.48 (0.26-0.63) [0.34, 0.68] (0.03) |
| webex | hgb | 17.9 (15.1-23.6) | 0.61 (0.56-0.70) [0.48, 0.77] (0.04) | 0.60 (0.52-0.70) [0.46, 0.75] (0.04) | 0.56 (0.48-0.67) [0.40, 0.74] (0.04) | 0.44 (0.33-0.52) [0.32, 0.60] (0.03) |
| webex | logreg | 17.9 (13.5-21.0) | 0.54 (0.48-0.59) [0.35, 0.73] (0.03) | 0.53 (0.44-0.59) [0.35, 0.72] (0.03) | 0.46 (0.37-0.56) [0.29, 0.65] (0.03) | 0.37 (0.26-0.44) [0.24, 0.53] (0.02) |
| webex | traffic_change | 86.3 (69.9-108.0) | 0.52 (0.33-0.63) [0.36, 0.72] (0.16) | 0.50 (0.33-0.59) [0.34, 0.72] (0.16) | 0.47 (0.30-0.56) [0.30, 0.68] (0.15) | 0.32 (0.15-0.37) [0.18, 0.49] (0.11) |

20 false alarms/hour validation budget (`fa20`; realised rates in the table):

| app | method | FA/h: mean (range) | warned >= 1 s: mean (range) [CI] (random) | >= 2 s | >= 3 s | >= 5 s |
|---|---|---|---|---|---|---|
| meet | random_forest | 14.2 (11.7-16.6) | 0.44 (0.38-0.52) [0.33, 0.57] (0.04) | 0.33 (0.29-0.40) [0.22, 0.46] (0.04) | 0.25 (0.19-0.29) [0.15, 0.37] (0.03) | 0.20 (0.15-0.23) [0.10, 0.31] (0.02) |
| meet | hgb | 12.2 (7.3-16.6) | 0.37 (0.23-0.44) [0.27, 0.49] (0.04) | 0.27 (0.17-0.31) [0.17, 0.38] (0.03) | 0.19 (0.10-0.25) [0.11, 0.28] (0.03) | 0.15 (0.10-0.19) [0.07, 0.23] (0.02) |
| meet | logreg | 14.0 (11.2-18.6) | 0.24 (0.19-0.29) [0.14, 0.36] (0.05) | 0.20 (0.15-0.23) [0.10, 0.30] (0.04) | 0.16 (0.12-0.19) [0.08, 0.26] (0.04) | 0.11 (0.10-0.12) [0.04, 0.20] (0.02) |
| meet | traffic_change | 4.8 (2.9-6.8) | 0.00 (0.00-0.00) [0.00, 0.00] (0.01) | 0.00 (0.00-0.00) [0.00, 0.00] (0.01) | 0.00 (0.00-0.00) [0.00, 0.00] (0.00) | 0.00 (0.00-0.00) [0.00, 0.00] (0.00) |
| teams | random_forest | 12.6 (10.9-15.6) | 0.18 (0.14-0.20) [0.13, 0.23] (0.04) | 0.15 (0.13-0.18) [0.10, 0.21] (0.03) | 0.13 (0.10-0.15) [0.09, 0.18] (0.03) | 0.08 (0.06-0.10) [0.04, 0.11] (0.03) |
| teams | hgb | 14.6 (10.9-17.1) | 0.19 (0.14-0.26) [0.14, 0.23] (0.04) | 0.16 (0.12-0.22) [0.12, 0.20] (0.03) | 0.12 (0.08-0.17) [0.08, 0.16] (0.03) | 0.08 (0.06-0.10) [0.05, 0.11] (0.03) |
| teams | logreg | 13.4 (9.6-15.6) | 0.07 (0.06-0.08) [0.04, 0.11] (0.03) | 0.05 (0.03-0.06) [0.02, 0.08] (0.02) | 0.04 (0.03-0.06) [0.02, 0.08] (0.02) | 0.04 (0.02-0.05) [0.01, 0.07] (0.02) |
| teams | traffic_change | 14.2 (10.9-17.1) | 0.06 (0.05-0.08) [0.03, 0.10] (0.03) | 0.06 (0.05-0.07) [0.03, 0.10] (0.03) | 0.04 (0.04-0.06) [0.02, 0.08] (0.03) | 0.04 (0.02-0.05) [0.01, 0.07] (0.02) |
| webex | random_forest | 14.8 (12.5-20.0) | 0.50 (0.41-0.59) [0.35, 0.67] (0.04) | 0.47 (0.41-0.56) [0.33, 0.65] (0.04) | 0.45 (0.37-0.56) [0.30, 0.63] (0.04) | 0.39 (0.26-0.48) [0.26, 0.57] (0.04) |
| webex | hgb | 13.5 (11.5-15.8) | 0.52 (0.41-0.63) [0.38, 0.66] (0.03) | 0.48 (0.37-0.56) [0.35, 0.63] (0.03) | 0.44 (0.33-0.52) [0.28, 0.61] (0.03) | 0.32 (0.22-0.44) [0.21, 0.47] (0.02) |
| webex | logreg | 16.6 (14.4-19.4) | 0.56 (0.41-0.70) [0.40, 0.71] (0.03) | 0.55 (0.41-0.67) [0.39, 0.71] (0.03) | 0.49 (0.41-0.63) [0.35, 0.63] (0.03) | 0.39 (0.33-0.48) [0.27, 0.54] (0.02) |
| webex | traffic_change | 3.7 (3.0-5.6) | 0.00 (0.00-0.00) [0.00, 0.00] (0.00) | 0.00 (0.00-0.00) [0.00, 0.00] (0.00) | 0.00 (0.00-0.00) [0.00, 0.00] (0.00) | 0.00 (0.00-0.00) [0.00, 0.00] (0.00) |

- **The median lead is uninformative.** Rate-matched random alarms reach median leads of 3-7 s, similar to the
  models' (draw 0, `results/lead_shares_<app>.csv`), because the few onsets they hit can be hit anywhere in the
  10 s window. Only the share warned is evidence.
- **The shares are well above random.** At valF1, random forest warns 38% / 30% / 22% of Meet onsets at least
  2 / 3 / 5 s ahead (random 4% / 4% / 2%), Teams 41% / 36% / 26% (random 13% / 12% / 9%), Webex 59% / 57% / 48%
  (random 4% / 4% / 3%). Every random forest difference from random excludes 0, e.g. >= 3 s: Meet +0.26 [+0.13,
  +0.38], Teams +0.24 [+0.17, +0.31], Webex +0.53 [+0.36, +0.71].
- **At a low alarm rate the budget is small.** With the 20/hour validation budget (realised 13-15/hour),
  random forest warns 25% of Meet, 13% of Teams and 45% of Webex onsets at least 3 s ahead (differences from
  random +0.22 [+0.11, +0.34], +0.10 [+0.05, +0.15], +0.41 [+0.27, +0.57]); at >= 5 s Teams is only +0.05
  [+0.01, +0.09] above random.
- Draw-0 versions of these tables, with method-minus-random differences for every threshold, are in
  `results/lead_shares_<app>.csv`.

### 7.6 Split by impairment type

Cells (random forest, h = 1, valF1): share of the cell's onsets warned >= x s ahead, mean across the five fold
draws (min-max across draws) (rate-matched random, mean). Onset and call counts are fixed by the labels and are
the same in every draw. No CIs are given for this split: most cells are small, and the range across draws is
the more honest measure of how far a cell can move. Profile cells use the fields of the
impairment-profile ids, read as throughput mean (f1), throughput spread (f2/f1), latency (f3) and loss (f5);
these meanings are inferred, not documented (section 8.4). Tertiles are over the app's calls. The two shape
rules were fixed before any result was seen:
- *fps shape* (label only): "gradual" if the frame rate already dipped to <= 0.85 x baseline in the 5 s before
  the onset, else "step".
- *traffic shape* (**circular**): "gradual" if the median downlink packet rate over [t-3, t-1] is < 0.9 x the
  median over [t-13, t-4], else "step". The models see these packets, so a longer warning for "gradual" is
  partly built in.
| app | split | cell | calls | onsets | warned >= 1 s: mean (range) (random) | >= 3 s | >= 5 s |
|---|---|---|---|---|---|---|---|
| meet | all | all | 299 | 48 | 0.53 (0.46-0.60) (0.05) | 0.30 (0.25-0.38) (0.04) | 0.22 (0.21-0.25) (0.02) |
| meet | throughput f1 | low (<= 539) | 100 | 9 | 0.33 (0.11-0.44) (0.09) | 0.18 (0.00-0.33) (0.09) | 0.11 (0.00-0.22) (0.09) |
| meet | throughput f1 | mid | 99 | 22 | 0.50 (0.45-0.55) (0.04) | 0.32 (0.27-0.41) (0.03) | 0.20 (0.18-0.23) (0.02) |
| meet | throughput f1 | high (> 2730) | 100 | 17 | 0.68 (0.53-0.76) (0.04) | 0.33 (0.24-0.41) (0.02) | 0.31 (0.24-0.35) (0.00) |
| meet | throughput spread f2/f1 | low (<= 0.207) | 100 | 15 | 0.61 (0.53-0.67) (0.01) | 0.35 (0.27-0.40) (0.01) | 0.32 (0.27-0.33) (0.00) |
| meet | throughput spread f2/f1 | mid | 99 | 18 | 0.57 (0.50-0.67) (0.04) | 0.29 (0.22-0.39) (0.03) | 0.20 (0.17-0.28) (0.02) |
| meet | throughput spread f2/f1 | high (> 0.359) | 100 | 15 | 0.41 (0.33-0.47) (0.08) | 0.25 (0.20-0.33) (0.07) | 0.15 (0.13-0.20) (0.05) |
| meet | latency f3 | low (<= 32) | 103 | 4 | 0.15 (0.00-0.25) (0.10) | 0.05 (0.00-0.25) (0.10) | 0.05 (0.00-0.25) (0.10) |
| meet | latency f3 | mid | 96 | 5 | 0.68 (0.60-0.80) (0.04) | 0.00 (0.00-0.00) (0.00) | 0.00 (0.00-0.00) (0.00) |
| meet | latency f3 | high (> 101) | 100 | 39 | 0.55 (0.49-0.62) (0.04) | 0.36 (0.31-0.46) (0.04) | 0.27 (0.23-0.31) (0.02) |
| meet | loss f5 | 0 | 267 | 43 | 0.54 (0.47-0.60) (0.03) | 0.30 (0.26-0.40) (0.02) | 0.24 (0.21-0.28) (0.01) |
| meet | loss f5 | > 0 | 32 | 5 | 0.48 (0.40-0.60) (0.20) | 0.24 (0.20-0.40) (0.20) | 0.04 (0.00-0.20) (0.16) |
| meet | fps shape | step | 3 | 3 | 0.20 (0.00-0.67) (0.00) | 0.07 (0.00-0.33) (0.00) | 0.07 (0.00-0.33) (0.00) |
| meet | fps shape | gradual | 35 | 45 | 0.56 (0.49-0.62) (0.05) | 0.31 (0.27-0.40) (0.04) | 0.23 (0.22-0.27) (0.03) |
| meet | traffic shape (circular) | step | 16 | 18 | 0.48 (0.33-0.61) (0.07) | 0.10 (0.00-0.17) (0.04) | 0.09 (0.00-0.17) (0.04) |
| meet | traffic shape (circular) | gradual | 26 | 30 | 0.57 (0.53-0.63) (0.03) | 0.41 (0.37-0.50) (0.03) | 0.30 (0.27-0.33) (0.01) |
| teams | all | all | 291 | 125 | 0.45 (0.37-0.54) (0.14) | 0.36 (0.30-0.42) (0.12) | 0.26 (0.19-0.31) (0.09) |
| teams | throughput f1 | low (<= 545) | 97 | 73 | 0.49 (0.40-0.60) (0.16) | 0.41 (0.30-0.49) (0.13) | 0.32 (0.22-0.40) (0.10) |
| teams | throughput f1 | mid | 97 | 30 | 0.41 (0.33-0.53) (0.11) | 0.32 (0.30-0.40) (0.09) | 0.19 (0.17-0.20) (0.06) |
| teams | throughput f1 | high (> 2720) | 97 | 22 | 0.36 (0.32-0.41) (0.12) | 0.25 (0.23-0.27) (0.11) | 0.15 (0.09-0.18) (0.09) |
| teams | throughput spread f2/f1 | low (<= 0.207) | 97 | 31 | 0.50 (0.45-0.58) (0.15) | 0.37 (0.35-0.39) (0.13) | 0.25 (0.19-0.29) (0.09) |
| teams | throughput spread f2/f1 | mid | 97 | 31 | 0.34 (0.26-0.48) (0.13) | 0.21 (0.16-0.26) (0.12) | 0.10 (0.03-0.13) (0.10) |
| teams | throughput spread f2/f1 | high (> 0.362) | 97 | 63 | 0.47 (0.38-0.59) (0.14) | 0.43 (0.33-0.54) (0.11) | 0.34 (0.27-0.41) (0.08) |
| teams | latency f3 | low (<= 32) | 100 | 24 | 0.52 (0.46-0.58) (0.14) | 0.46 (0.42-0.50) (0.11) | 0.36 (0.25-0.42) (0.08) |
| teams | latency f3 | mid | 95 | 27 | 0.38 (0.33-0.52) (0.10) | 0.26 (0.22-0.33) (0.07) | 0.19 (0.15-0.22) (0.06) |
| teams | latency f3 | high (> 100) | 96 | 74 | 0.45 (0.34-0.57) (0.15) | 0.36 (0.27-0.43) (0.13) | 0.25 (0.19-0.31) (0.10) |
| teams | loss f5 | 0 | 260 | 105 | 0.46 (0.39-0.51) (0.14) | 0.37 (0.31-0.40) (0.11) | 0.26 (0.21-0.30) (0.08) |
| teams | loss f5 | > 0 | 31 | 20 | 0.39 (0.25-0.70) (0.15) | 0.31 (0.20-0.55) (0.12) | 0.25 (0.10-0.40) (0.10) |
| teams | fps shape | step | 36 | 37 | 0.43 (0.41-0.49) (0.17) | 0.30 (0.24-0.32) (0.15) | 0.23 (0.19-0.27) (0.12) |
| teams | fps shape | gradual | 59 | 88 | 0.45 (0.35-0.57) (0.12) | 0.38 (0.30-0.47) (0.10) | 0.27 (0.18-0.33) (0.07) |
| teams | traffic shape (circular) | step | 52 | 66 | 0.40 (0.32-0.52) (0.14) | 0.35 (0.26-0.42) (0.11) | 0.28 (0.18-0.38) (0.08) |
| teams | traffic shape (circular) | gradual | 50 | 59 | 0.50 (0.42-0.58) (0.14) | 0.37 (0.34-0.42) (0.12) | 0.24 (0.20-0.27) (0.09) |
| webex | all | all | 299 | 27 | 0.61 (0.48-0.74) (0.04) | 0.57 (0.41-0.70) (0.04) | 0.48 (0.26-0.63) (0.03) |
| webex | throughput f1 | low (<= 559) | 100 | 23 | 0.70 (0.57-0.87) (0.05) | 0.66 (0.48-0.83) (0.05) | 0.56 (0.30-0.74) (0.03) |
| webex | throughput f1 | mid | 99 | 4 | 0.05 (0.00-0.25) (0.00) | 0.05 (0.00-0.25) (0.00) | 0.05 (0.00-0.25) (0.00) |
| webex | throughput f1 | high (> 2780) | 100 | 0 | -- | -- | -- |
| webex | throughput spread f2/f1 | low (<= 0.207) | 100 | 11 | 0.45 (0.27-0.64) (0.04) | 0.38 (0.18-0.55) (0.04) | 0.38 (0.18-0.55) (0.02) |
| webex | throughput spread f2/f1 | mid | 99 | 7 | 0.86 (0.71-1.00) (0.09) | 0.83 (0.57-1.00) (0.09) | 0.80 (0.43-1.00) (0.09) |
| webex | throughput spread f2/f1 | high (> 0.354) | 100 | 9 | 0.60 (0.44-0.67) (0.02) | 0.60 (0.44-0.67) (0.02) | 0.36 (0.22-0.56) (0.00) |
| webex | latency f3 | low (<= 32) | 102 | 3 | 0.73 (0.33-1.00) (0.07) | 0.73 (0.33-1.00) (0.07) | 0.60 (0.33-1.00) (0.00) |
| webex | latency f3 | mid | 97 | 13 | 0.38 (0.23-0.54) (0.03) | 0.32 (0.15-0.46) (0.03) | 0.25 (0.08-0.38) (0.02) |
| webex | latency f3 | high (> 101) | 100 | 11 | 0.84 (0.73-0.91) (0.05) | 0.82 (0.64-0.91) (0.05) | 0.73 (0.45-0.91) (0.05) |
| webex | loss f5 | 0 | 267 | 18 | 0.68 (0.50-0.83) (0.04) | 0.62 (0.39-0.78) (0.04) | 0.56 (0.22-0.78) (0.03) |
| webex | loss f5 | > 0 | 32 | 9 | 0.47 (0.33-0.56) (0.04) | 0.47 (0.33-0.56) (0.04) | 0.33 (0.22-0.44) (0.02) |
| webex | fps shape | step | 14 | 14 | 0.67 (0.50-0.79) (0.07) | 0.67 (0.50-0.79) (0.07) | 0.63 (0.36-0.79) (0.06) |
| webex | fps shape | gradual | 9 | 13 | 0.54 (0.46-0.69) (0.02) | 0.46 (0.31-0.62) (0.02) | 0.32 (0.15-0.46) (0.00) |
| webex | traffic shape (circular) | step | 16 | 21 | 0.66 (0.52-0.81) (0.06) | 0.61 (0.43-0.76) (0.06) | 0.51 (0.29-0.71) (0.04) |
| webex | traffic shape (circular) | gradual | 6 | 6 | 0.43 (0.33-0.50) (0.00) | 0.43 (0.33-0.50) (0.00) | 0.37 (0.17-0.50) (0.00) |

Below, "per draw" gives the difference between two cells in each of the five draws (draws 0-4).
- **Where onsets are.** Meet onsets concentrate in high-latency profiles (39 of 48, f3 > 101); Teams onsets in
  low-throughput (73 of 125, f1 <= 545) and high-latency (74) profiles; Webex onsets almost only in
  low-throughput profiles (23 of 27).
- **Loss: no effect established.** Teams calls with non-zero loss (20 onsets) are warned >= 1 s ahead 0.39
  (0.25-0.70) of the time against 0.46 (0.39-0.51) without loss; per draw the difference is -0.24, -0.13, +0.19,
  -0.03, -0.14, so its sign is not stable. The other loss cells have fewer than 10 onsets.
- **Gradual vs step (fps rule, label only): not established in general.** The fps rule labels 45 of 48 Meet
  onsets gradual, so it does not split Meet. In Teams, gradual onsets are warned >= 3 s ahead 0.38 (0.30-0.47)
  vs 0.30 (0.24-0.32) for step; per draw +0.10, +0.14, +0.14, +0.04, -0.00, small and not consistently above 0.
  In Webex the direction is the opposite: step onsets do better, 0.67 (0.50-0.79) vs 0.46 (0.31-0.62); per draw
  +0.17 to +0.33, with only 14 and 13 onsets.
- **Traffic rule (circular).** Meet onsets preceded by a falling packet rate are warned >= 3 s ahead far more
  often (0.41 (0.37-0.50) vs 0.10 (0.00-0.17); per draw +0.23 to +0.40). This is expected by construction: the
  model sees the same packet-rate drop. Teams shows no gap (per draw -0.05 to +0.08); in Webex step onsets do
  better (0.61 vs 0.43, 21 and 6 onsets).
- The profile ids describe fixed per-call settings (mean and spread), not the time course of the impairment,
  so the data cannot separate step from gradual impairments directly.
- *Correction:* an earlier version of this section used fold draw 0 only and reported a loss effect for Teams
  (0.25 vs 0.49 warned >= 1 s). Over five draws that gap shrinks to 0.39 vs 0.46 and changes sign in one draw.
  Draw-0 tables with paired bootstrap CIs remain in `results/impairment_split_<app>.csv`.

### 7.7 Feature variants: downlink vs uplink vs both

Mean across five fold draws (range) [95% CI of the mean], valF1 threshold:

| app | h (s) | method | F1, downlink: mean (range) [CI] | uplink only | both | recall @ 20 FA/h, down / up / both (means) |
|---|---|---|---|---|---|---|
| meet | 1 | random_forest | 0.45 (0.36-0.50) [0.35, 0.54] | 0.22 (0.21-0.24) [0.16, 0.28] | 0.44 (0.37-0.50) [0.35, 0.53] | 0.49 / 0.19 / 0.49 |
| meet | 1 | hgb | 0.40 (0.31-0.44) [0.31, 0.48] | 0.21 (0.16-0.26) [0.15, 0.27] | 0.40 (0.34-0.43) [0.31, 0.48] | 0.40 / 0.19 / 0.37 |
| meet | 1 | logreg | 0.29 (0.25-0.31) [0.21, 0.37] | 0.20 (0.18-0.23) [0.14, 0.26] | 0.29 (0.26-0.33) [0.20, 0.37] | 0.25 / 0.17 / 0.25 |
| meet | 3 | random_forest | 0.27 (0.21-0.31) [0.19, 0.34] | 0.17 (0.13-0.19) [0.11, 0.22] | 0.28 (0.23-0.30) [0.20, 0.34] | 0.21 / 0.10 / 0.20 |
| meet | 3 | hgb | 0.22 (0.19-0.25) [0.15, 0.28] | 0.16 (0.13-0.17) [0.11, 0.21] | 0.21 (0.19-0.23) [0.15, 0.28] | 0.20 / 0.15 / 0.20 |
| meet | 3 | logreg | 0.20 (0.14-0.22) [0.12, 0.26] | 0.12 (0.11-0.15) [0.08, 0.17] | 0.19 (0.11-0.26) [0.13, 0.26] | 0.19 / 0.11 / 0.19 |
| meet | 5 | random_forest | 0.23 (0.20-0.28) [0.15, 0.30] | 0.07 (0.04-0.09) [0.04, 0.10] | 0.22 (0.19-0.29) [0.14, 0.29] | 0.17 / 0.05 / 0.16 |
| meet | 5 | hgb | 0.18 (0.15-0.22) [0.12, 0.24] | 0.08 (0.05-0.13) [0.04, 0.11] | 0.19 (0.15-0.25) [0.13, 0.25] | 0.20 / 0.06 / 0.18 |
| meet | 5 | logreg | 0.13 (0.12-0.19) [0.08, 0.18] | 0.09 (0.06-0.11) [0.06, 0.12] | 0.13 (0.10-0.17) [0.07, 0.18] | 0.11 / 0.05 / 0.12 |
| teams | 1 | random_forest | 0.32 (0.29-0.33) [0.27, 0.37] | 0.24 (0.19-0.28) [0.19, 0.29] | 0.31 (0.30-0.32) [0.26, 0.36] | 0.18 / 0.14 / 0.18 |
| teams | 1 | hgb | 0.31 (0.29-0.33) [0.27, 0.36] | 0.22 (0.22-0.23) [0.18, 0.27] | 0.31 (0.30-0.33) [0.26, 0.37] | 0.19 / 0.12 / 0.20 |
| teams | 1 | logreg | 0.28 (0.26-0.29) [0.23, 0.33] | 0.22 (0.21-0.27) [0.18, 0.27] | 0.27 (0.24-0.28) [0.22, 0.32] | 0.07 / 0.09 / 0.10 |
| teams | 3 | random_forest | 0.25 (0.22-0.29) [0.21, 0.29] | 0.21 (0.20-0.22) [0.17, 0.26] | 0.25 (0.23-0.27) [0.21, 0.30] | 0.15 / 0.13 / 0.15 |
| teams | 3 | hgb | 0.25 (0.22-0.28) [0.20, 0.29] | 0.20 (0.16-0.21) [0.16, 0.24] | 0.24 (0.23-0.26) [0.20, 0.29] | 0.16 / 0.14 / 0.16 |
| teams | 3 | logreg | 0.22 (0.20-0.24) [0.18, 0.27] | 0.21 (0.19-0.23) [0.16, 0.25] | 0.23 (0.22-0.24) [0.19, 0.27] | 0.05 / 0.07 / 0.06 |
| teams | 5 | random_forest | 0.21 (0.18-0.24) [0.17, 0.25] | 0.19 (0.18-0.21) [0.15, 0.23] | 0.20 (0.19-0.21) [0.16, 0.24] | 0.12 / 0.10 / 0.12 |
| teams | 5 | hgb | 0.20 (0.17-0.23) [0.16, 0.24] | 0.18 (0.15-0.19) [0.14, 0.22] | 0.21 (0.19-0.22) [0.16, 0.24] | 0.12 / 0.09 / 0.13 |
| teams | 5 | logreg | 0.21 (0.19-0.22) [0.17, 0.25] | 0.18 (0.16-0.19) [0.14, 0.21] | 0.21 (0.20-0.22) [0.17, 0.24] | 0.05 / 0.03 / 0.05 |
| webex | 1 | random_forest | 0.32 (0.29-0.38) [0.24, 0.40] | 0.14 (0.11-0.17) [0.09, 0.21] | 0.35 (0.34-0.36) [0.27, 0.43] | 0.60 / 0.19 / 0.61 |
| webex | 1 | hgb | 0.34 (0.29-0.36) [0.25, 0.43] | 0.11 (0.09-0.15) [0.06, 0.17] | 0.33 (0.30-0.39) [0.25, 0.41] | 0.65 / 0.22 / 0.67 |
| webex | 1 | logreg | 0.30 (0.29-0.32) [0.22, 0.41] | 0.07 (0.02-0.10) [0.04, 0.10] | 0.33 (0.28-0.37) [0.24, 0.43] | 0.65 / 0.01 / 0.67 |
| webex | 3 | random_forest | 0.31 (0.29-0.39) [0.24, 0.39] | 0.12 (0.10-0.14) [0.06, 0.18] | 0.31 (0.25-0.41) [0.24, 0.38] | 0.60 / 0.19 / 0.59 |
| webex | 3 | hgb | 0.31 (0.28-0.33) [0.24, 0.39] | 0.09 (0.07-0.12) [0.05, 0.14] | 0.32 (0.26-0.38) [0.23, 0.41] | 0.47 / 0.19 / 0.62 |
| webex | 3 | logreg | 0.30 (0.27-0.33) [0.22, 0.39] | 0.05 (0.04-0.06) [0.02, 0.07] | 0.30 (0.27-0.34) [0.22, 0.39] | 0.47 / 0.01 / 0.45 |
| webex | 5 | random_forest | 0.28 (0.26-0.31) [0.22, 0.34] | 0.10 (0.08-0.13) [0.05, 0.16] | 0.26 (0.21-0.29) [0.20, 0.31] | 0.51 / 0.16 / 0.53 |
| webex | 5 | hgb | 0.24 (0.18-0.29) [0.17, 0.31] | 0.09 (0.04-0.13) [0.05, 0.14] | 0.24 (0.18-0.35) [0.18, 0.31] | 0.30 / 0.22 / 0.34 |
| webex | 5 | logreg | 0.25 (0.19-0.29) [0.17, 0.31] | 0.04 (0.03-0.05) [0.02, 0.06] | 0.25 (0.20-0.28) [0.18, 0.31] | 0.27 / 0.00 / 0.30 |

- **Downlink beats uplink** for every app and model. At h = 1, random forest averages 0.45 with downlink and 0.22
  with uplink on Meet (CIs 0.35-0.54 and 0.16-0.28 do not overlap), 0.32 and 0.14 on Webex, 0.32 and 0.24 on
  Teams; recall at 20 false alarms/hour falls from 0.49 to 0.19 on Meet and from 0.60 to 0.19 on Webex.
- **Both directions add nothing reliable.** h = 1 F1 with "both" is within -0.01 to +0.03 of downlink for every
  method and app (five-draw means), with overlapping CIs.

Draw-0 tables with per-draw CIs:

Downlink only (primary), uplink only, and both directions (downlink statistics plus uplink counts and uplink/downlink ratios), each at the calibrated label shift. Event-F1 at the validation-F1 threshold and recall at 20 false alarms/h read off the pooled out-of-fold curve, 95% CIs.

### meet (label shift 1 s)

| h (s) | method | F1 downlink | F1 uplink | F1 both | recall@20 FA/h downlink | recall@20 FA/h uplink | recall@20 FA/h both |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | 0.20 [0.13, 0.26] | 0.08 [0.05, 0.12] | 0.20 [0.13, 0.26] | 0.00 [0.00, 0.00] | 0.02 [0.00, 0.07] | 0.00 [0.00, 0.00] |
| 1 | logreg | 0.25 [0.16, 0.34] | 0.18 [0.11, 0.25] | 0.26 [0.16, 0.35] | 0.19 [0.08, 0.35] | 0.19 [0.08, 0.29] | 0.17 [0.07, 0.41] |
| 1 | random_forest | 0.50 [0.39, 0.60] | 0.23 [0.15, 0.31] | 0.48 [0.38, 0.57] | 0.58 [0.33, 0.74] | 0.19 [0.09, 0.33] | 0.62 [0.31, 0.77] |
| 1 | hgb | 0.43 [0.33, 0.52] | 0.19 [0.12, 0.26] | 0.38 [0.28, 0.48] | 0.35 [0.22, 0.74] | 0.17 [0.02, 0.30] | 0.33 [0.21, 0.67] |
| 3 | traffic_change | 0.13 [0.07, 0.19] | 0.07 [0.03, 0.10] | 0.13 [0.07, 0.19] | 0.00 [0.00, 0.00] | 0.02 [0.00, 0.07] | 0.00 [0.00, 0.00] |
| 3 | logreg | 0.14 [0.06, 0.22] | 0.12 [0.06, 0.18] | 0.11 [0.05, 0.18] | 0.15 [0.06, 0.26] | 0.12 [0.04, 0.24] | 0.15 [0.05, 0.26] |
| 3 | random_forest | 0.31 [0.20, 0.39] | 0.16 [0.09, 0.24] | 0.30 [0.20, 0.39] | 0.23 [0.12, 0.36] | 0.10 [0.02, 0.25] | 0.21 [0.10, 0.44] |
| 3 | hgb | 0.24 [0.15, 0.32] | 0.16 [0.10, 0.23] | 0.22 [0.13, 0.30] | 0.17 [0.06, 0.29] | 0.10 [0.02, 0.24] | 0.23 [0.12, 0.36] |
| 5 | traffic_change | 0.12 [0.07, 0.18] | 0.05 [0.03, 0.07] | 0.12 [0.07, 0.18] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 5 | logreg | 0.12 [0.06, 0.18] | 0.06 [0.02, 0.11] | 0.11 [0.05, 0.17] | 0.06 [0.00, 0.14] | 0.06 [0.00, 0.12] | 0.06 [0.02, 0.14] |
| 5 | random_forest | 0.28 [0.17, 0.39] | 0.06 [0.02, 0.10] | 0.29 [0.18, 0.39] | 0.15 [0.05, 0.40] | 0.04 [0.00, 0.11] | 0.15 [0.06, 0.40] |
| 5 | hgb | 0.22 [0.13, 0.31] | 0.07 [0.03, 0.11] | 0.25 [0.15, 0.34] | 0.25 [0.13, 0.36] | 0.06 [0.00, 0.15] | 0.23 [0.11, 0.34] |

### teams (label shift 1 s)

| h (s) | method | F1 downlink | F1 uplink | F1 both | recall@20 FA/h downlink | recall@20 FA/h uplink | recall@20 FA/h both |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | 0.25 [0.20, 0.30] | 0.18 [0.13, 0.22] | 0.25 [0.20, 0.30] | 0.11 [0.04, 0.16] | 0.07 [0.03, 0.12] | 0.11 [0.04, 0.16] |
| 1 | logreg | 0.26 [0.20, 0.31] | 0.21 [0.15, 0.27] | 0.24 [0.18, 0.29] | 0.08 [0.04, 0.14] | 0.10 [0.04, 0.18] | 0.12 [0.06, 0.18] |
| 1 | random_forest | 0.33 [0.27, 0.39] | 0.28 [0.21, 0.33] | 0.32 [0.26, 0.38] | 0.18 [0.12, 0.29] | 0.12 [0.06, 0.17] | 0.16 [0.10, 0.32] |
| 1 | hgb | 0.31 [0.25, 0.37] | 0.23 [0.18, 0.29] | 0.33 [0.27, 0.40] | 0.23 [0.17, 0.31] | 0.14 [0.07, 0.22] | 0.22 [0.17, 0.30] |
| 3 | traffic_change | 0.19 [0.15, 0.23] | 0.13 [0.10, 0.17] | 0.19 [0.15, 0.23] | 0.08 [0.03, 0.13] | 0.06 [0.02, 0.11] | 0.08 [0.03, 0.13] |
| 3 | logreg | 0.24 [0.18, 0.29] | 0.23 [0.17, 0.28] | 0.24 [0.19, 0.30] | 0.04 [0.02, 0.08] | 0.06 [0.02, 0.11] | 0.07 [0.03, 0.12] |
| 3 | random_forest | 0.25 [0.20, 0.31] | 0.22 [0.17, 0.28] | 0.27 [0.22, 0.33] | 0.17 [0.11, 0.23] | 0.11 [0.06, 0.16] | 0.15 [0.10, 0.22] |
| 3 | hgb | 0.22 [0.17, 0.27] | 0.21 [0.15, 0.28] | 0.26 [0.19, 0.32] | 0.16 [0.10, 0.23] | 0.14 [0.08, 0.20] | 0.16 [0.10, 0.23] |
| 5 | traffic_change | 0.15 [0.11, 0.19] | 0.10 [0.07, 0.14] | 0.15 [0.11, 0.19] | 0.06 [0.02, 0.11] | 0.04 [0.01, 0.07] | 0.06 [0.02, 0.11] |
| 5 | logreg | 0.21 [0.16, 0.25] | 0.16 [0.12, 0.21] | 0.22 [0.17, 0.26] | 0.05 [0.02, 0.09] | 0.03 [0.01, 0.07] | 0.06 [0.02, 0.10] |
| 5 | random_forest | 0.20 [0.15, 0.25] | 0.21 [0.16, 0.27] | 0.21 [0.16, 0.26] | 0.14 [0.08, 0.20] | 0.13 [0.07, 0.19] | 0.13 [0.07, 0.19] |
| 5 | hgb | 0.19 [0.14, 0.23] | 0.19 [0.15, 0.24] | 0.19 [0.14, 0.23] | 0.13 [0.08, 0.18] | 0.11 [0.05, 0.19] | 0.14 [0.05, 0.20] |

### webex (label shift 1 s)

| h (s) | method | F1 downlink | F1 uplink | F1 both | recall@20 FA/h downlink | recall@20 FA/h uplink | recall@20 FA/h both |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | 0.09 [0.05, 0.14] | 0.04 [0.02, 0.07] | 0.09 [0.05, 0.14] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 1 | logreg | 0.30 [0.20, 0.41] | 0.09 [0.05, 0.14] | 0.29 [0.19, 0.39] | 0.63 [0.26, 0.92] | 0.04 [0.00, 0.11] | 0.59 [0.34, 0.90] |
| 1 | random_forest | 0.30 [0.21, 0.39] | 0.17 [0.08, 0.26] | 0.34 [0.26, 0.43] | 0.56 [0.40, 0.85] | 0.19 [0.05, 0.39] | 0.63 [0.42, 0.86] |
| 1 | hgb | 0.29 [0.20, 0.39] | 0.11 [0.05, 0.17] | 0.31 [0.21, 0.41] | 0.56 [0.45, 0.95] | 0.11 [0.03, 0.29] | 0.52 [0.39, 0.94] |
| 3 | traffic_change | 0.08 [0.04, 0.13] | 0.03 [0.01, 0.06] | 0.08 [0.04, 0.13] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 3 | logreg | 0.33 [0.24, 0.44] | 0.06 [0.03, 0.09] | 0.30 [0.19, 0.40] | 0.63 [0.25, 0.85] | 0.00 [0.00, 0.00] | 0.41 [0.31, 0.80] |
| 3 | random_forest | 0.29 [0.20, 0.39] | 0.14 [0.07, 0.22] | 0.31 [0.24, 0.39] | 0.52 [0.29, 0.84] | 0.22 [0.08, 0.43] | 0.56 [0.36, 0.86] |
| 3 | hgb | 0.33 [0.23, 0.44] | 0.08 [0.03, 0.15] | 0.26 [0.14, 0.38] | 0.41 [0.26, 0.74] | 0.15 [0.00, 0.32] | 0.70 [0.30, 0.89] |
| 5 | traffic_change | 0.04 [0.02, 0.07] | 0.02 [0.01, 0.04] | 0.04 [0.02, 0.07] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 5 | logreg | 0.19 [0.10, 0.27] | 0.04 [0.01, 0.07] | 0.20 [0.11, 0.28] | 0.22 [0.11, 0.72] | 0.00 [0.00, 0.00] | 0.33 [0.20, 0.68] |
| 5 | random_forest | 0.26 [0.20, 0.33] | 0.10 [0.00, 0.20] | 0.27 [0.19, 0.35] | 0.44 [0.16, 0.78] | 0.19 [0.04, 0.36] | 0.56 [0.23, 0.83] |
| 5 | hgb | 0.25 [0.16, 0.33] | 0.09 [0.03, 0.16] | 0.20 [0.12, 0.29] | 0.19 [0.10, 0.63] | 0.22 [0.08, 0.43] | 0.33 [0.19, 0.72] |

### 7.8 Sensitivity to label alignment and to recovery-tail onsets (downlink)

Mean across five fold draws (range) [95% CI of the mean], valF1 threshold:

| app | h (s) | method | F1, shift 0: mean (range) [CI] | shift 1 (calibrated) | shift 2 | recall @ 20 FA/h, shift 0 / 1 / 2 (means) |
|---|---|---|---|---|---|---|
| meet | 1 | random_forest | 0.54 (0.52-0.56) [0.45, 0.61] | 0.45 (0.36-0.50) [0.35, 0.54] | 0.36 (0.33-0.39) [0.25, 0.45] | 0.68 / 0.49 / 0.38 |
| meet | 1 | hgb | 0.48 (0.39-0.53) [0.39, 0.56] | 0.40 (0.31-0.44) [0.31, 0.48] | 0.29 (0.20-0.35) [0.20, 0.38] | 0.47 / 0.40 / 0.31 |
| meet | 1 | logreg | 0.40 (0.38-0.44) [0.31, 0.48] | 0.29 (0.25-0.31) [0.21, 0.37] | 0.26 (0.24-0.28) [0.18, 0.35] | 0.35 / 0.25 / 0.26 |
| meet | 3 | random_forest | 0.35 (0.30-0.39) [0.26, 0.43] | 0.27 (0.21-0.31) [0.19, 0.34] | 0.25 (0.22-0.32) [0.17, 0.33] | 0.32 / 0.21 / 0.27 |
| meet | 3 | hgb | 0.30 (0.29-0.30) [0.22, 0.37] | 0.22 (0.19-0.25) [0.15, 0.28] | 0.24 (0.19-0.28) [0.15, 0.31] | 0.31 / 0.20 / 0.24 |
| meet | 3 | logreg | 0.29 (0.26-0.31) [0.21, 0.36] | 0.20 (0.14-0.22) [0.12, 0.26] | 0.19 (0.17-0.22) [0.12, 0.26] | 0.25 / 0.19 / 0.21 |
| meet | 5 | random_forest | 0.21 (0.17-0.28) [0.14, 0.27] | 0.23 (0.20-0.28) [0.15, 0.30] | 0.20 (0.14-0.25) [0.11, 0.28] | 0.20 / 0.17 / 0.24 |
| meet | 5 | hgb | 0.18 (0.13-0.21) [0.12, 0.24] | 0.18 (0.15-0.22) [0.12, 0.24] | 0.14 (0.11-0.20) [0.08, 0.20] | 0.15 / 0.20 / 0.19 |
| meet | 5 | logreg | 0.16 (0.14-0.18) [0.10, 0.23] | 0.13 (0.12-0.19) [0.08, 0.18] | 0.14 (0.11-0.18) [0.07, 0.20] | 0.17 / 0.11 / 0.13 |
| teams | 1 | random_forest | 0.36 (0.32-0.40) [0.31, 0.41] | 0.32 (0.29-0.33) [0.27, 0.37] | 0.30 (0.29-0.30) [0.24, 0.35] | 0.21 / 0.18 / 0.15 |
| teams | 1 | hgb | 0.34 (0.31-0.36) [0.28, 0.39] | 0.31 (0.29-0.33) [0.27, 0.36] | 0.28 (0.25-0.31) [0.23, 0.33] | 0.23 / 0.19 / 0.17 |
| teams | 1 | logreg | 0.33 (0.31-0.36) [0.27, 0.38] | 0.28 (0.26-0.29) [0.23, 0.33] | 0.25 (0.24-0.26) [0.20, 0.31] | 0.19 / 0.07 / 0.08 |
| teams | 3 | random_forest | 0.27 (0.25-0.31) [0.23, 0.32] | 0.25 (0.22-0.29) [0.21, 0.29] | 0.25 (0.23-0.29) [0.21, 0.29] | 0.13 / 0.15 / 0.14 |
| teams | 3 | hgb | 0.26 (0.23-0.28) [0.22, 0.30] | 0.25 (0.22-0.28) [0.20, 0.29] | 0.25 (0.21-0.27) [0.20, 0.29] | 0.16 / 0.16 / 0.15 |
| teams | 3 | logreg | 0.25 (0.22-0.26) [0.20, 0.30] | 0.22 (0.20-0.24) [0.18, 0.27] | 0.23 (0.20-0.24) [0.18, 0.27] | 0.08 / 0.05 / 0.07 |
| teams | 5 | random_forest | 0.21 (0.18-0.23) [0.17, 0.25] | 0.21 (0.18-0.24) [0.17, 0.25] | 0.20 (0.19-0.21) [0.16, 0.24] | 0.12 / 0.12 / 0.11 |
| teams | 5 | hgb | 0.19 (0.17-0.22) [0.15, 0.24] | 0.20 (0.17-0.23) [0.16, 0.24] | 0.21 (0.19-0.24) [0.17, 0.25] | 0.12 / 0.12 / 0.10 |
| teams | 5 | logreg | 0.19 (0.17-0.20) [0.15, 0.22] | 0.21 (0.19-0.22) [0.17, 0.25] | 0.19 (0.18-0.19) [0.15, 0.23] | 0.07 / 0.05 / 0.05 |
| webex | 1 | random_forest | 0.32 (0.29-0.36) [0.25, 0.38] | 0.32 (0.29-0.38) [0.24, 0.40] | 0.31 (0.29-0.34) [0.23, 0.40] | 0.53 / 0.60 / 0.56 |
| webex | 1 | hgb | 0.32 (0.31-0.34) [0.25, 0.38] | 0.34 (0.29-0.36) [0.25, 0.43] | 0.33 (0.30-0.38) [0.26, 0.40] | 0.59 / 0.65 / 0.57 |
| webex | 1 | logreg | 0.28 (0.20-0.34) [0.20, 0.36] | 0.30 (0.29-0.32) [0.22, 0.41] | 0.28 (0.20-0.36) [0.20, 0.35] | 0.51 / 0.65 / 0.60 |
| webex | 3 | random_forest | 0.28 (0.23-0.31) [0.21, 0.33] | 0.31 (0.29-0.39) [0.24, 0.39] | 0.27 (0.25-0.30) [0.19, 0.36] | 0.47 / 0.60 / 0.52 |
| webex | 3 | hgb | 0.27 (0.23-0.31) [0.20, 0.33] | 0.31 (0.28-0.33) [0.24, 0.39] | 0.27 (0.23-0.31) [0.20, 0.35] | 0.44 / 0.47 / 0.48 |
| webex | 3 | logreg | 0.30 (0.26-0.35) [0.21, 0.39] | 0.30 (0.27-0.33) [0.22, 0.39] | 0.26 (0.22-0.29) [0.18, 0.33] | 0.57 / 0.47 / 0.45 |
| webex | 5 | random_forest | 0.24 (0.22-0.27) [0.18, 0.29] | 0.28 (0.26-0.31) [0.22, 0.34] | 0.24 (0.22-0.26) [0.17, 0.29] | 0.40 / 0.51 / 0.42 |
| webex | 5 | hgb | 0.22 (0.20-0.23) [0.16, 0.26] | 0.24 (0.18-0.29) [0.17, 0.31] | 0.23 (0.21-0.26) [0.17, 0.29] | 0.27 / 0.30 / 0.33 |
| webex | 5 | logreg | 0.22 (0.18-0.27) [0.14, 0.28] | 0.25 (0.19-0.29) [0.17, 0.31] | 0.25 (0.21-0.30) [0.17, 0.32] | 0.31 / 0.27 / 0.36 |

The calibrated shift is 1. At h = 1, random forest F1 at shifts 0 / 1 / 2 averages 0.54 / 0.45 / 0.36 for Meet,
0.36 / 0.32 / 0.30 for Teams and 0.32 / 0.32 / 0.31 for Webex; Meet's recall at 20 false alarms/hour goes 0.68 /
0.49 / 0.38. One second of misalignment therefore moves Meet's h = 1 result by about 0.09 F1 in either direction,
and Meet's apparent early warning at shift 0 is partly label timing. The effect fades with the horizon (Meet
random forest at h = 5: 0.21 / 0.23 / 0.20) and is small or absent for Teams and Webex. Onset counts fall slightly
as the shift grows (Meet 54 / 48 / 42), so the columns are not on identical onset sets.

*Correction:* an earlier version of this section, based on fold draw 0 alone (Meet 0.52 / 0.50 / 0.34), said the
step from shift 0 to 1 had become small. That draw is the best of the five at shift 1; over five draws the step is
0.09. Draw-0 tables for every shift remain below for reference.

Shift S = label at second t is the original fps at t+S (labels moved S s earlier vs the packets). Shifts 0/1/2 fixed in advance; the calibrated shift (primary) is marked. Onset counts differ across shifts (onsets move into the 10 s startup skip or off the end of short calls), so rows are not on identical onset sets.

### meet (onsets: shift 0: 54, shift 1: 48, shift 2: 42)

| h (s) | method | F1, shift 0 | F1, shift 1 (primary) | F1, shift 2 | recall@20 FA/h, shift 0 | recall@20 FA/h, shift 1 (primary) | recall@20 FA/h, shift 2 |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | F1 0.31 [0.23, 0.39] | F1 0.20 [0.13, 0.26] | F1 0.15 [0.09, 0.21] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 1 | logreg | F1 0.38 [0.28, 0.48] | F1 0.25 [0.16, 0.34] | F1 0.26 [0.16, 0.35] | 0.35 [0.25, 0.62] | 0.19 [0.08, 0.35] | 0.33 [0.19, 0.51] |
| 1 | random_forest | F1 0.52 [0.43, 0.61] | F1 0.50 [0.39, 0.60] | F1 0.34 [0.23, 0.44] | 0.70 [0.39, 0.82] | 0.58 [0.33, 0.74] | 0.40 [0.26, 0.61] |
| 1 | hgb | F1 0.52 [0.39, 0.63] | F1 0.43 [0.33, 0.52] | F1 0.20 [0.11, 0.29] | 0.50 [0.37, 0.74] | 0.35 [0.22, 0.74] | 0.24 [0.11, 0.37] |
| 3 | traffic_change | F1 0.20 [0.14, 0.26] | F1 0.13 [0.07, 0.19] | F1 0.09 [0.05, 0.13] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 3 | logreg | F1 0.26 [0.18, 0.35] | F1 0.14 [0.06, 0.22] | F1 0.22 [0.14, 0.30] | 0.24 [0.14, 0.37] | 0.15 [0.06, 0.26] | 0.21 [0.08, 0.35] |
| 3 | random_forest | F1 0.35 [0.23, 0.46] | F1 0.31 [0.20, 0.39] | F1 0.26 [0.15, 0.38] | 0.31 [0.20, 0.55] | 0.23 [0.12, 0.36] | 0.24 [0.12, 0.39] |
| 3 | hgb | F1 0.30 [0.21, 0.39] | F1 0.24 [0.15, 0.32] | F1 0.26 [0.15, 0.36] | 0.33 [0.21, 0.48] | 0.17 [0.06, 0.29] | 0.24 [0.05, 0.38] |
| 5 | traffic_change | F1 0.11 [0.06, 0.17] | F1 0.12 [0.07, 0.18] | F1 0.10 [0.05, 0.16] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 5 | logreg | F1 0.14 [0.05, 0.24] | F1 0.12 [0.06, 0.18] | F1 0.15 [0.07, 0.23] | 0.15 [0.07, 0.24] | 0.06 [0.00, 0.14] | 0.14 [0.04, 0.26] |
| 5 | random_forest | F1 0.17 [0.11, 0.24] | F1 0.28 [0.17, 0.39] | F1 0.22 [0.11, 0.33] | 0.22 [0.12, 0.32] | 0.15 [0.05, 0.40] | 0.24 [0.12, 0.37] |
| 5 | hgb | F1 0.18 [0.11, 0.26] | F1 0.22 [0.13, 0.31] | F1 0.12 [0.05, 0.18] | 0.13 [0.05, 0.24] | 0.25 [0.13, 0.36] | 0.14 [0.05, 0.31] |

### teams (onsets: shift 0: 127, shift 1: 125, shift 2: 124)

| h (s) | method | F1, shift 0 | F1, shift 1 (primary) | F1, shift 2 | recall@20 FA/h, shift 0 | recall@20 FA/h, shift 1 (primary) | recall@20 FA/h, shift 2 |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | F1 0.30 [0.23, 0.36] | F1 0.25 [0.20, 0.30] | F1 0.24 [0.19, 0.29] | 0.26 [0.18, 0.33] | 0.11 [0.04, 0.16] | 0.09 [0.03, 0.14] |
| 1 | logreg | F1 0.36 [0.29, 0.43] | F1 0.26 [0.20, 0.31] | F1 0.26 [0.21, 0.32] | 0.20 [0.13, 0.32] | 0.08 [0.04, 0.14] | 0.10 [0.05, 0.15] |
| 1 | random_forest | F1 0.34 [0.28, 0.40] | F1 0.33 [0.27, 0.39] | F1 0.29 [0.23, 0.35] | 0.20 [0.14, 0.30] | 0.18 [0.12, 0.29] | 0.16 [0.10, 0.24] |
| 1 | hgb | F1 0.33 [0.26, 0.39] | F1 0.31 [0.25, 0.37] | F1 0.28 [0.22, 0.34] | 0.24 [0.17, 0.31] | 0.23 [0.17, 0.31] | 0.16 [0.10, 0.23] |
| 3 | traffic_change | F1 0.20 [0.15, 0.25] | F1 0.19 [0.15, 0.23] | F1 0.22 [0.18, 0.26] | 0.09 [0.05, 0.17] | 0.08 [0.03, 0.13] | 0.06 [0.02, 0.11] |
| 3 | logreg | F1 0.26 [0.20, 0.32] | F1 0.24 [0.18, 0.29] | F1 0.23 [0.17, 0.28] | 0.09 [0.05, 0.15] | 0.04 [0.02, 0.08] | 0.07 [0.03, 0.11] |
| 3 | random_forest | F1 0.27 [0.22, 0.32] | F1 0.25 [0.20, 0.31] | F1 0.24 [0.18, 0.29] | 0.11 [0.06, 0.17] | 0.17 [0.11, 0.23] | 0.15 [0.10, 0.25] |
| 3 | hgb | F1 0.25 [0.19, 0.31] | F1 0.22 [0.17, 0.27] | F1 0.24 [0.19, 0.29] | 0.14 [0.08, 0.20] | 0.16 [0.10, 0.23] | 0.12 [0.06, 0.17] |
| 5 | traffic_change | F1 0.15 [0.11, 0.19] | F1 0.15 [0.11, 0.19] | F1 0.16 [0.12, 0.20] | 0.07 [0.03, 0.13] | 0.06 [0.02, 0.11] | 0.02 [0.00, 0.06] |
| 5 | logreg | F1 0.18 [0.13, 0.23] | F1 0.21 [0.16, 0.25] | F1 0.19 [0.15, 0.23] | 0.08 [0.03, 0.14] | 0.05 [0.02, 0.09] | 0.05 [0.01, 0.09] |
| 5 | random_forest | F1 0.18 [0.14, 0.22] | F1 0.20 [0.15, 0.25] | F1 0.21 [0.16, 0.26] | 0.12 [0.07, 0.17] | 0.14 [0.08, 0.20] | 0.09 [0.04, 0.15] |
| 5 | hgb | F1 0.18 [0.13, 0.23] | F1 0.19 [0.14, 0.23] | F1 0.20 [0.14, 0.25] | 0.09 [0.05, 0.15] | 0.13 [0.08, 0.18] | 0.05 [0.01, 0.09] |

### webex (onsets: shift 0: 30, shift 1: 27, shift 2: 24)

| h (s) | method | F1, shift 0 | F1, shift 1 (primary) | F1, shift 2 | recall@20 FA/h, shift 0 | recall@20 FA/h, shift 1 (primary) | recall@20 FA/h, shift 2 |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | F1 0.10 [0.06, 0.15] | F1 0.09 [0.05, 0.14] | F1 0.10 [0.05, 0.15] | 0.00 [0.00, 0.06] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 1 | logreg | F1 0.34 [0.21, 0.48] | F1 0.30 [0.20, 0.41] | F1 0.24 [0.14, 0.34] | 0.63 [0.36, 0.91] | 0.63 [0.26, 0.92] | 0.71 [0.35, 0.92] |
| 1 | random_forest | F1 0.36 [0.28, 0.47] | F1 0.30 [0.21, 0.39] | F1 0.32 [0.23, 0.42] | 0.50 [0.36, 0.88] | 0.56 [0.40, 0.85] | 0.50 [0.35, 1.00] |
| 1 | hgb | F1 0.34 [0.27, 0.42] | F1 0.29 [0.20, 0.39] | F1 0.31 [0.23, 0.38] | 0.63 [0.44, 0.83] | 0.56 [0.45, 0.95] | 0.67 [0.50, 0.87] |
| 3 | traffic_change | F1 0.08 [0.04, 0.12] | F1 0.08 [0.04, 0.13] | F1 0.08 [0.04, 0.14] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 3 | logreg | F1 0.35 [0.23, 0.46] | F1 0.33 [0.24, 0.44] | F1 0.22 [0.14, 0.31] | 0.60 [0.35, 0.83] | 0.63 [0.25, 0.85] | 0.46 [0.30, 0.84] |
| 3 | random_forest | F1 0.31 [0.22, 0.40] | F1 0.29 [0.20, 0.39] | F1 0.29 [0.18, 0.41] | 0.50 [0.21, 0.81] | 0.52 [0.29, 0.84] | 0.54 [0.33, 0.90] |
| 3 | hgb | F1 0.30 [0.22, 0.37] | F1 0.33 [0.23, 0.44] | F1 0.26 [0.19, 0.33] | 0.53 [0.24, 0.84] | 0.41 [0.26, 0.74] | 0.54 [0.44, 0.85] |
| 5 | traffic_change | F1 0.06 [0.03, 0.10] | F1 0.04 [0.02, 0.07] | F1 0.08 [0.04, 0.12] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 5 | logreg | F1 0.19 [0.11, 0.27] | F1 0.19 [0.10, 0.27] | F1 0.21 [0.11, 0.30] | 0.30 [0.17, 0.61] | 0.22 [0.11, 0.72] | 0.33 [0.17, 0.75] |
| 5 | random_forest | F1 0.27 [0.18, 0.35] | F1 0.26 [0.20, 0.33] | F1 0.22 [0.13, 0.31] | 0.33 [0.15, 0.65] | 0.44 [0.16, 0.78] | 0.54 [0.24, 0.81] |
| 5 | hgb | F1 0.20 [0.12, 0.29] | F1 0.25 [0.16, 0.33] | F1 0.26 [0.17, 0.35] | 0.23 [0.12, 0.53] | 0.19 [0.10, 0.63] | 0.33 [0.16, 0.70] |

Onsets that begin inside the previous episode's recovery tail (10 Meet, 16 Teams, 0 Webex at shift 1) are kept
in the primary analysis. Dropping them (and masking the 10 s before each):

| app | h (s) | method | F1, all onsets | F1, tail onsets dropped (1 repeat) | FA/h, dropped | recall@20 FA/h, all | recall@20 FA/h, dropped |
|---|---|---|---|---|---|---|---|
| meet | 1 | traffic_change | 0.20 [0.13, 0.26] | 0.19 [0.12, 0.26] | 81.5 | 0.00 | 0.00 |
| meet | 1 | logreg | 0.25 [0.16, 0.34] | 0.24 [0.16, 0.33] | 46.1 | 0.19 | 0.21 |
| meet | 1 | random_forest | 0.50 [0.39, 0.60] | 0.35 [0.25, 0.44] | 34.8 | 0.58 | 0.32 |
| meet | 1 | hgb | 0.43 [0.33, 0.52] | 0.28 [0.18, 0.37] | 42.7 | 0.35 | 0.39 |
| meet | 3 | traffic_change | 0.13 [0.07, 0.19] | 0.12 [0.06, 0.18] | 89.3 | 0.00 | 0.00 |
| meet | 3 | logreg | 0.14 [0.06, 0.22] | 0.17 [0.09, 0.24] | 62.8 | 0.15 | 0.16 |
| meet | 3 | random_forest | 0.31 [0.20, 0.39] | 0.17 [0.10, 0.26] | 48.6 | 0.23 | 0.21 |
| meet | 3 | hgb | 0.24 [0.15, 0.32] | 0.17 [0.10, 0.25] | 55.0 | 0.17 | 0.18 |
| meet | 5 | traffic_change | 0.12 [0.07, 0.18] | 0.10 [0.05, 0.16] | 79.5 | 0.00 | 0.00 |
| meet | 5 | logreg | 0.12 [0.06, 0.18] | 0.10 [0.03, 0.18] | 46.6 | 0.06 | 0.05 |
| meet | 5 | random_forest | 0.28 [0.17, 0.39] | 0.16 [0.08, 0.24] | 50.1 | 0.15 | 0.16 |
| meet | 5 | hgb | 0.22 [0.13, 0.31] | 0.10 [0.06, 0.16] | 107.0 | 0.25 | 0.13 |
| meet |  | onsets: 48 -> 38 |  |  |  |  |  |
| teams | 1 | traffic_change | 0.25 [0.20, 0.30] | 0.22 [0.17, 0.27] | 99.1 | 0.11 | 0.10 |
| teams | 1 | logreg | 0.26 [0.20, 0.31] | 0.26 [0.21, 0.32] | 83.8 | 0.08 | 0.03 |
| teams | 1 | random_forest | 0.33 [0.27, 0.39] | 0.31 [0.24, 0.39] | 42.2 | 0.18 | 0.21 |
| teams | 1 | hgb | 0.31 [0.25, 0.37] | 0.29 [0.22, 0.36] | 43.8 | 0.23 | 0.24 |
| teams | 3 | traffic_change | 0.19 [0.15, 0.23] | 0.18 [0.14, 0.22] | 117.9 | 0.08 | 0.07 |
| teams | 3 | logreg | 0.24 [0.18, 0.29] | 0.21 [0.16, 0.26] | 115.7 | 0.04 | 0.04 |
| teams | 3 | random_forest | 0.25 [0.20, 0.31] | 0.27 [0.20, 0.33] | 51.6 | 0.17 | 0.16 |
| teams | 3 | hgb | 0.22 [0.17, 0.27] | 0.25 [0.19, 0.30] | 68.5 | 0.16 | 0.17 |
| teams | 5 | traffic_change | 0.15 [0.11, 0.19] | 0.13 [0.09, 0.17] | 146.7 | 0.06 | 0.06 |
| teams | 5 | logreg | 0.21 [0.16, 0.25] | 0.20 [0.15, 0.24] | 125.7 | 0.05 | 0.06 |
| teams | 5 | random_forest | 0.20 [0.15, 0.25] | 0.20 [0.14, 0.25] | 85.7 | 0.14 | 0.08 |
| teams | 5 | hgb | 0.19 [0.14, 0.23] | 0.22 [0.16, 0.27] | 74.7 | 0.13 | 0.13 |
| teams |  | onsets: 125 -> 109 |  |  |  |  |  |
| webex | 1 | traffic_change | 0.09 [0.05, 0.14] | 0.09 [0.05, 0.14] | 108.0 | 0.00 | 0.00 |
| webex | 1 | logreg | 0.30 [0.20, 0.41] | 0.30 [0.20, 0.41] | 21.0 | 0.63 | 0.63 |
| webex | 1 | random_forest | 0.30 [0.21, 0.39] | 0.30 [0.21, 0.39] | 27.9 | 0.56 | 0.56 |
| webex | 1 | hgb | 0.29 [0.20, 0.39] | 0.29 [0.20, 0.39] | 23.6 | 0.56 | 0.56 |
| webex | 3 | traffic_change | 0.08 [0.04, 0.13] | 0.08 [0.04, 0.13] | 90.9 | 0.00 | 0.00 |
| webex | 3 | logreg | 0.33 [0.24, 0.44] | 0.33 [0.24, 0.44] | 21.0 | 0.63 | 0.63 |
| webex | 3 | random_forest | 0.29 [0.20, 0.39] | 0.29 [0.20, 0.39] | 24.3 | 0.52 | 0.52 |
| webex | 3 | hgb | 0.33 [0.23, 0.44] | 0.33 [0.23, 0.44] | 14.1 | 0.41 | 0.41 |
| webex | 5 | traffic_change | 0.04 [0.02, 0.07] | 0.04 [0.02, 0.07] | 122.1 | 0.00 | 0.00 |
| webex | 5 | logreg | 0.19 [0.10, 0.27] | 0.19 [0.10, 0.27] | 19.4 | 0.22 | 0.22 |
| webex | 5 | random_forest | 0.26 [0.20, 0.33] | 0.26 [0.20, 0.33] | 26.3 | 0.44 | 0.44 |
| webex | 5 | hgb | 0.25 [0.16, 0.33] | 0.25 [0.16, 0.33] | 26.3 | 0.19 | 0.19 |
| webex |  | onsets: 27 -> 27 |  |  |  |  |  |

- **Meet's single-repeat drop (0.50 -> 0.35) is mostly a different fold draw.** The fold builder balances onsets
  per fold, so removing 10 onsets reassigns profiles to folds. The 10 tail onsets themselves were never warned
  in the primary run (the seconds before them lie in the masked recovery period), so dropping them from the
  primary run's own alarms would *raise* its F1 to at least 0.55 (29 of 38 warned, at most 39 false alarms).
- **Five fold draws settle it** (`results/repeats5/`, seeds 2000-2004): Meet random forest h = 1 F1 has mean 0.45
  (range 0.36-0.50) with all onsets and 0.42 (0.35-0.47) with tail onsets dropped; gradient boosting 0.40
  (0.31-0.44) and 0.35 (0.28-0.43). Dropping tail onsets therefore costs about 0.03-0.05 on average.
- This is how the fold-draw spread was found, and why every headline number is now the mean across five draws
  (section 7.1).
- Teams changes little without its 16 tail onsets (random forest 0.33 -> 0.31 in draw 0); Webex has none.

### 7.9 Label-lag diagnostic and the traffic rule

Best lag between downlink byte rate and the current fps (unshifted; negative: fps changes after the traffic).
The counter convention alone puts the fps 1 s late (section 6.3), so -1 is the expected value:

| dataset | app | calls | calls with a lag | -3 | -2 | -1 | +0 | +1 | +2 | +3 |
|---|---|---|---|---|---|---|---|---|---|---|
| in_lab | meet | 299 | 299 | 20 | 99 | 107 | 22 | 24 | 15 | 12 |
| in_lab | teams | 291 | 288 | 2 | 19 | 160 | 14 | 10 | 12 | 71 |
| in_lab | webex | 299 | 280 | 67 | 26 | 136 | 16 | 18 | 12 | 5 |

Over +-10 s:

| dataset | app | calls | calls with a lag | <= -6 | -5..-4 | -3 | -2 | -1 | 0 | +1 | +2 | +3 | +4..+5 | >= +6 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| in_lab | meet | 299 | 299 | 29 | 18 | 12 | 82 | 90 | 9 | 11 | 5 | 4 | 15 | 24 |
| in_lab | teams | 291 | 288 | 6 | 0 | 2 | 19 | 150 | 11 | 9 | 9 | 10 | 37 | 35 |
| in_lab | webex | 299 | 280 | 26 | 26 | 43 | 19 | 117 | 14 | 13 | 1 | 1 | 3 | 17 |

- **Teams:** 150 of 288 calls sit exactly at -1; 72 have the fps changing 4 s or more *before* the downlink bytes.
- **Meet:** 172 of 299 calls sit at -1 or -2, with tails both ways.
- **Webex:** 117 of 280 at -1, but 69 at -3 to -5.
- Whole-call correlation picks one lag per call; it does not show that the lag holds at each onset.

**Why the traffic rule recalls nothing at low false-alarm rates.** Ties are not the cause: scores near the top
are distinct, and only 1 (Meet), 11 (Teams) and 9 (Webex) valid seconds score exactly 1
(`14_traffic_rule_diag.py`).

| app | valid seconds | distinct scores | seconds at score 0 | seconds at score 1 | max score | top-40 seconds: onset follows in 1-10 s / in a call with no onset / distinct calls |
|---|---|---|---|---|---|---|
| meet | 7363 | 3328 | 4036 | 1 | 1.00 | 0 / 40 / 26 |
| teams | 11573 | 5519 | 6045 | 11 | 1.00 | 4 / 31 / 28 |
| webex | 10968 | 4930 | 6028 | 9 | 1.00 | 0 / 40 / 17 |

Pooled curve at the top score quantiles (h = 1):

| app | score quantile | threshold | alarms | warned / onsets | FA/h |
|---|---|---|---|---|---|
| meet | 0.9995 | 0.884 | 4 | 0/48 | 2.0 |
| meet | 0.9990 | 0.862 | 7 | 0/48 | 3.4 |
| meet | 0.9980 | 0.839 | 13 | 0/48 | 6.4 |
| meet | 0.9950 | 0.796 | 25 | 0/48 | 12.2 |
| meet | 0.9900 | 0.730 | 41 | 0/48 | 20.0 |
| meet | 0.9800 | 0.635 | 59 | 1/48 | 28.4 |
| meet | 0.9700 | 0.533 | 83 | 5/48 | 38.1 |
| meet | 0.9500 | 0.408 | 125 | 15/48 | 53.8 |
| meet | 0.9000 | 0.212 | 238 | 29/48 | 102.2 |
| teams | 0.9995 | 1.000 | 11 | 1/125 | 3.1 |
| teams | 0.9990 | 0.997 | 12 | 1/125 | 3.4 |
| teams | 0.9980 | 0.973 | 19 | 3/125 | 5.0 |
| teams | 0.9950 | 0.795 | 43 | 6/125 | 11.5 |
| teams | 0.9900 | 0.689 | 76 | 14/125 | 19.3 |
| teams | 0.9800 | 0.580 | 129 | 21/125 | 33.6 |
| teams | 0.9700 | 0.505 | 175 | 26/125 | 46.3 |
| teams | 0.9500 | 0.406 | 238 | 41/125 | 61.3 |
| teams | 0.9000 | 0.225 | 404 | 69/125 | 104.2 |
| webex | 0.9995 | 1.000 | 5 | 0/27 | 1.6 |
| webex | 0.9990 | 0.914 | 6 | 0/27 | 2.0 |
| webex | 0.9980 | 0.805 | 12 | 0/27 | 3.9 |
| webex | 0.9950 | 0.572 | 36 | 0/27 | 11.8 |
| webex | 0.9900 | 0.440 | 78 | 0/27 | 25.6 |
| webex | 0.9800 | 0.329 | 142 | 4/27 | 45.3 |
| webex | 0.9700 | 0.229 | 193 | 7/27 | 61.1 |
| webex | 0.9500 | 0.130 | 273 | 17/27 | 84.0 |
| webex | 0.9000 | 0.063 | 534 | 23/27 | 167.7 |

Meet's and Webex's 40 largest downlink byte-rate drops are all in calls without any onset, and none is
followed by an onset within 1-10 s (Teams: 31 of 40 in calls without an onset, 4 followed by one). Large
relative byte drops are mostly not frame-rate drops. The score was therefore not changed.

## 8. Additional experiments (downlink features, shift 1)

Same folds, masks, threshold rule, scoring and bootstrap as section 7, via `cv_helpers.py`, run for the same five
fold draws (seeds 2000-2004) and combined by `22_combine_draws.py` like section 7.1.

### 8.1 Estimator baseline: estimate the frame rate, then alarm on the estimate

A gradient-boosting regressor estimates the current fps from the same causal features. Its estimate is
run through the onset logic (own baseline; flag when the estimate is <= 0.6 x baseline).
`estimator_rule` alarms on every flagged second with no tuning; `estimator_score` thresholds
`1 - estimate/baseline` on validation (`10_estimator_baseline.py`).

Mean across five fold draws (range) [95% CI of the mean]; the last column is the paired difference from the
direct random forest on the same folds:

| app | h (s) | method | F1: mean (range) [CI] | FA/h: mean (range) | recall @ 20 FA/h | F1 minus random forest: mean (range across draws) [CI] |
|---|---|---|---|---|---|---|
| meet | 1 | estimator_rule | 0.26 (0.25-0.29) [0.15, 0.37] | 14.7 (12.7-16.6) | -- | -0.18 (-0.24 to -0.11) [-0.31, -0.05] |
| meet | 3 | estimator_rule | 0.17 (0.15-0.19) [0.08, 0.26] | 16.8 (14.2-19.1) | -- | -0.10 (-0.15 to -0.06) [-0.21, +0.02] |
| meet | 5 | estimator_rule | 0.09 (0.06-0.11) [0.02, 0.17] | 18.5 (16.1-21.0) | -- | -0.14 (-0.19 to -0.10) [-0.23, -0.04] |
| meet | 1 | estimator_score | 0.25 (0.24-0.27) [0.17, 0.34] | 39.3 (29.8-52.3) | 0.17 (0.06-0.31) [0.07, 0.38] | -0.19 (-0.25 to -0.11) [-0.29, -0.09] |
| meet | 3 | estimator_score | 0.17 (0.12-0.20) [0.11, 0.23] | 50.0 (36.2-60.1) | 0.06 (0.00-0.15) [0.02, 0.20] | -0.10 (-0.18 to -0.01) [-0.17, -0.03] |
| meet | 5 | estimator_score | 0.09 (0.07-0.10) [0.05, 0.14] | 57.3 (25.9-69.9) | 0.03 (0.00-0.08) [0.00, 0.09] | -0.14 (-0.21 to -0.10) [-0.21, -0.07] |
| meet | 1 | random_forest | 0.45 (0.36-0.50) [0.35, 0.54] | 20.3 (12.7-24.9) | 0.49 (0.44-0.58) [0.35, 0.67] | -- |
| meet | 3 | random_forest | 0.27 (0.21-0.31) [0.19, 0.34] | 40.8 (30.8-65.5) | 0.21 (0.17-0.23) [0.13, 0.32] | -- |
| meet | 5 | random_forest | 0.23 (0.20-0.28) [0.15, 0.30] | 30.2 (21.0-47.9) | 0.17 (0.15-0.21) [0.09, 0.29] | -- |
| meet |  | regressor MAE 1.05 fps (1.03-1.07) |  |  |  |  |
| teams | 1 | estimator_rule | 0.23 (0.21-0.25) [0.17, 0.28] | 21.8 (20.8-23.3) | -- | -0.09 (-0.12 to -0.06) [-0.15, -0.03] |
| teams | 3 | estimator_rule | 0.17 (0.16-0.19) [0.11, 0.21] | 23.9 (22.7-25.5) | -- | -0.08 (-0.13 to -0.03) [-0.14, -0.03] |
| teams | 5 | estimator_rule | 0.12 (0.10-0.15) [0.08, 0.17] | 25.4 (23.6-28.0) | -- | -0.09 (-0.14 to -0.06) [-0.13, -0.04] |
| teams | 1 | estimator_score | 0.30 (0.28-0.31) [0.25, 0.35] | 50.2 (35.2-56.6) | 0.13 (0.13-0.14) [0.10, 0.23] | -0.02 (-0.03 to -0.01) [-0.06, +0.03] |
| teams | 3 | estimator_score | 0.22 (0.21-0.24) [0.18, 0.26] | 62.8 (50.4-70.3) | 0.09 (0.08-0.10) [0.05, 0.15] | -0.03 (-0.08 to -0.00) [-0.07, +0.01] |
| teams | 5 | estimator_score | 0.15 (0.11-0.19) [0.12, 0.18] | 104.3 (53.2-166.7) | 0.07 (0.06-0.10) [0.04, 0.11] | -0.06 (-0.13 to +0.01) [-0.09, -0.02] |
| teams | 1 | random_forest | 0.32 (0.29-0.33) [0.27, 0.37] | 53.6 (43.9-74.7) | 0.18 (0.16-0.21) [0.13, 0.27] | -- |
| teams | 3 | random_forest | 0.25 (0.22-0.29) [0.21, 0.29] | 61.9 (38.6-102.3) | 0.15 (0.12-0.19) [0.11, 0.20] | -- |
| teams | 5 | random_forest | 0.21 (0.18-0.24) [0.17, 0.25] | 85.6 (49.8-135.9) | 0.12 (0.10-0.14) [0.09, 0.17] | -- |
| teams |  | regressor MAE 2.07 fps (2.05-2.08) |  |  |  |  |
| webex | 1 | estimator_rule | 0.22 (0.18-0.26) [0.09, 0.35] | 7.5 (6.6-9.5) | -- | -0.10 (-0.20 to -0.03) [-0.22, +0.02] |
| webex | 3 | estimator_rule | 0.18 (0.14-0.22) [0.06, 0.32] | 7.9 (6.9-9.8) | -- | -0.13 (-0.24 to -0.07) [-0.23, -0.02] |
| webex | 5 | estimator_rule | 0.11 (0.04-0.18) [0.02, 0.19] | 8.6 (7.5-10.5) | -- | -0.17 (-0.25 to -0.13) [-0.26, -0.09] |
| webex | 1 | estimator_score | 0.19 (0.13-0.24) [0.09, 0.29] | 18.2 (9.8-22.3) | 0.32 (0.22-0.44) [0.18, 0.49] | -0.13 (-0.20 to -0.05) [-0.23, -0.05] |
| webex | 3 | estimator_score | 0.14 (0.07-0.20) [0.07, 0.21] | 46.2 (13.1-142.8) | 0.27 (0.15-0.37) [0.14, 0.43] | -0.17 (-0.23 to -0.09) [-0.24, -0.11] |
| webex | 5 | estimator_score | 0.11 (0.05-0.16) [0.05, 0.16] | 47.5 (15.4-141.5) | 0.19 (0.07-0.26) [0.09, 0.31] | -0.18 (-0.26 to -0.10) [-0.24, -0.11] |
| webex | 1 | random_forest | 0.32 (0.29-0.38) [0.24, 0.40] | 19.9 (9.2-27.9) | 0.60 (0.56-0.63) [0.43, 0.85] | -- |
| webex | 3 | random_forest | 0.31 (0.29-0.39) [0.24, 0.39] | 22.0 (14.4-28.9) | 0.60 (0.52-0.67) [0.36, 0.82] | -- |
| webex | 5 | random_forest | 0.28 (0.26-0.31) [0.22, 0.34] | 21.9 (17.1-26.3) | 0.51 (0.37-0.59) [0.32, 0.72] | -- |
| webex |  | regressor MAE 2.21 fps (2.17-2.25) |  |  |  |  |

- **The direct model wins on Meet** at every horizon: at h = 1 the fixed rule on the estimate is -0.18 [-0.31,
  -0.05] F1 behind random forest and the tuned score -0.19 [-0.29, -0.09], although the fps estimate itself is
  close (mean absolute error 1.05 fps). Only the fixed rule at h = 3 is not separable (-0.10 [-0.21, +0.02]).
- **Teams:** the direct model beats the fixed rule at every horizon (h = 1: -0.09 [-0.15, -0.03]) but ties the tuned
  score at h = 1 and 3 (-0.02 [-0.06, +0.03], -0.03 [-0.07, +0.01]); the tuned score needs 50-63 false alarms/hour.
  At h = 5 the direct model wins (-0.06 [-0.09, -0.02]).
- **Webex:** the fixed rule is not separable at h = 1 (-0.10 [-0.22, +0.02]); it runs at 7.6 false alarms/hour.
  The direct model wins against the fixed rule at h = 3 and 5 and against the tuned score at every horizon.
- The random forest in these runs reproduces section 7.1 exactly (five-draw means 0.45 / 0.32 / 0.32 at h = 1).

### 8.2 Feature importance (Meet, h = 1)

**Single fold draw (draw 0).** The five-draw rerun was stopped for time, so these numbers come from one fold
draw. For Meet random forest, draw 0 is the top of the five-draw range (0.50 vs mean 0.45). The CIs below
cover call sampling only and understate the uncertainty.

Families: rate (packet/byte counts and their context, silent seconds), packet size, inter-arrival,
bursts. With downlink features there is no uplink family.
- *Permutation:* one family's test-row columns are shuffled together; the threshold is unchanged.
- *Drop:* the model is retrained without that family.

Losses are paired bootstrap differences against the full model (`09_feature_importance.py`).

| model | variant | features (permuted or kept) | F1 | F1 loss vs full | recall@20 FA/h | recall@20 loss vs full | FA/h |
|---|---|---|---|---|---|---|---|
| random_forest | full | 32 | 0.50 [0.39, 0.60] | -- | 0.58 | -- | 19.1 |
| random_forest | perm:rate (pkts/bytes) | 13 | 0.11 [0.00, 0.23] | +0.39 [+0.25, +0.52] | 0.12 | +0.46 [+0.21, +0.59] | 2.4 |
| random_forest | perm:packet size | 5 | 0.51 [0.39, 0.62] | -0.01 [-0.08, +0.04] | 0.62 | -0.04 [-0.17, +0.21] | 17.6 |
| random_forest | perm:inter-arrival | 8 | 0.22 [0.09, 0.37] | +0.28 [+0.13, +0.42] | 0.23 | +0.35 [+0.10, +0.47] | 4.4 |
| random_forest | perm:bursts | 6 | 0.31 [0.17, 0.44] | +0.19 [+0.06, +0.32] | 0.44 | +0.15 [-0.09, +0.21] | 8.8 |
| random_forest | drop:rate (pkts/bytes) | 19 | 0.46 [0.35, 0.56] | +0.04 [-0.04, +0.13] | 0.48 | +0.10 [-0.13, +0.20] | 22.5 |
| random_forest | drop:packet size | 27 | 0.48 [0.38, 0.57] | +0.02 [-0.06, +0.10] | 0.60 | -0.02 [-0.20, +0.20] | 24.4 |
| random_forest | drop:inter-arrival | 24 | 0.49 [0.38, 0.58] | +0.01 [-0.04, +0.07] | 0.60 | -0.02 [-0.21, +0.12] | 19.1 |
| random_forest | drop:bursts | 26 | 0.50 [0.39, 0.60] | -0.00 [-0.04, +0.03] | 0.60 | -0.02 [-0.13, +0.19] | 18.6 |
| hgb | full | 32 | 0.43 [0.33, 0.52] | -- | 0.35 | -- | 31.3 |
| hgb | perm:rate (pkts/bytes) | 13 | 0.16 [0.08, 0.24] | +0.27 [+0.18, +0.37] | 0.12 | +0.23 [+0.04, +0.63] | 43.5 |
| hgb | perm:packet size | 5 | 0.41 [0.30, 0.50] | +0.03 [-0.05, +0.11] | 0.31 | +0.04 [-0.29, +0.38] | 31.8 |
| hgb | perm:inter-arrival | 8 | 0.29 [0.19, 0.38] | +0.14 [+0.02, +0.24] | 0.33 | +0.02 [-0.13, +0.42] | 30.3 |
| hgb | perm:bursts | 6 | 0.38 [0.27, 0.47] | +0.06 [-0.00, +0.12] | 0.31 | +0.04 [-0.06, +0.43] | 33.2 |
| hgb | drop:rate (pkts/bytes) | 19 | 0.30 [0.20, 0.38] | +0.14 [+0.05, +0.23] | 0.29 | +0.06 [-0.06, +0.45] | 35.7 |
| hgb | drop:packet size | 27 | 0.42 [0.30, 0.52] | +0.01 [-0.07, +0.10] | 0.33 | +0.02 [-0.23, +0.36] | 22.5 |
| hgb | drop:inter-arrival | 24 | 0.38 [0.27, 0.48] | +0.05 [-0.02, +0.12] | 0.42 | -0.06 [-0.21, +0.29] | 27.9 |
| hgb | drop:bursts | 26 | 0.46 [0.34, 0.56] | -0.03 [-0.10, +0.05] | 0.35 | +0.00 [-0.31, +0.26] | 22.0 |

- **Permutation:** the rate family matters most (random forest loses 0.39 F1 [0.25, 0.52], gradient boosting
  0.27 [0.18, 0.37]), then inter-arrival (0.28 [0.13, 0.42] and 0.14 [0.02, 0.24]). Bursts cost random forest
  0.19 [0.06, 0.32] but gradient boosting only 0.06 (CI includes 0). Packet size does not matter (-0.01 and
  +0.03, CIs include 0).
- **Drop-family retrain:** for random forest no single family is indispensable (every drop costs <= 0.04 F1,
  CIs include 0): rate and inter-arrival carry largely the same information (packet rate and mean
  inter-arrival time are nearly reciprocal), so a model retrained without one leans on the other. Gradient
  boosting does lose 0.14 [0.05, 0.23] without the rate family.
- One permutation per family and one fold draw; treat differences under about 0.05 as noise. Whether the family
  ranking holds across fold draws was not checked.

### 8.3 Meet <-> Teams transfer and a pooled model

Almost every profile is shared by a Meet and a Teams call, so "train on all of one app, drop test calls
whose profile appears in training" would remove nearly all target calls (counts below). Folds are therefore
built over the union of Meet and Teams profiles: a profile's calls of both apps sit in the same fold, and no
test call shares a profile with a training call. The threshold is chosen on the *source* app's validation
fold. The in-app condition is recomputed on these folds, so its numbers differ slightly from section 7.

Mean across five fold draws of the union folds (seeds 2000-2004) (range) [95% CI of the mean]; "vs in-app" is
the paired difference against the in-app model on the same target calls:

| target app | h (s) | model | condition | F1: mean (range) [CI] | FA/h (mean) | F1 vs in-app | recall @ 20 FA/h | recall @ 20 vs in-app |
|---|---|---|---|---|---|---|---|---|
| meet | 1 | random_forest | in-app | 0.45 (0.42-0.48) [0.36, 0.53] | 24.6 | -- | 0.38 (0.33-0.44) [0.28, 0.70] | -- |
| meet | 3 | random_forest | in-app | 0.29 (0.22-0.35) [0.21, 0.36] | 37.6 | -- | 0.21 (0.19-0.25) [0.13, 0.33] | -- |
| meet | 5 | random_forest | in-app | 0.25 (0.23-0.28) [0.16, 0.33] | 30.7 | -- | 0.20 (0.17-0.23) [0.10, 0.30] | -- |
| meet | 1 | hgb | in-app | 0.39 (0.36-0.42) [0.31, 0.47] | 27.4 | -- | 0.37 (0.35-0.42) [0.28, 0.52] | -- |
| meet | 3 | hgb | in-app | 0.23 (0.19-0.27) [0.17, 0.30] | 46.0 | -- | 0.22 (0.17-0.27) [0.13, 0.30] | -- |
| meet | 5 | hgb | in-app | 0.16 (0.12-0.19) [0.10, 0.21] | 56.9 | -- | 0.16 (0.08-0.25) [0.08, 0.25] | -- |
| meet | 1 | random_forest | transfer | 0.23 (0.17-0.28) [0.17, 0.29] | 67.7 | -0.22 (-0.29 to -0.17) [-0.29, -0.16] | 0.34 (0.31-0.38) [0.23, 0.47] | -0.03 (-0.10 to +0.00) [-0.34, +0.05] |
| meet | 3 | random_forest | transfer | 0.16 (0.11-0.21) [0.11, 0.21] | 80.3 | -0.13 (-0.21 to -0.02) [-0.20, -0.07] | 0.16 (0.10-0.25) [0.08, 0.23] | -0.05 (-0.08 to +0.00) [-0.18, +0.05] |
| meet | 5 | random_forest | transfer | 0.11 (0.07-0.13) [0.07, 0.15] | 106.8 | -0.14 (-0.16 to -0.10) [-0.21, -0.07] | 0.15 (0.08-0.21) [0.06, 0.23] | -0.05 (-0.08 to -0.02) [-0.16, +0.04] |
| meet | 1 | hgb | transfer | 0.21 (0.12-0.24) [0.15, 0.26] | 66.5 | -0.18 (-0.24 to -0.13) [-0.25, -0.12] | 0.24 (0.19-0.27) [0.15, 0.35] | -0.13 (-0.17 to -0.08) [-0.27, -0.03] |
| meet | 3 | hgb | transfer | 0.11 (0.09-0.15) [0.08, 0.15] | 124.3 | -0.12 (-0.17 to -0.07) [-0.17, -0.07] | 0.14 (0.08-0.17) [0.07, 0.22] | -0.08 (-0.19 to -0.04) [-0.18, +0.03] |
| meet | 5 | hgb | transfer | 0.10 (0.07-0.11) [0.06, 0.13] | 165.8 | -0.06 (-0.09 to -0.02) [-0.11, -0.01] | 0.11 (0.06-0.12) [0.04, 0.18] | -0.05 (-0.12 to +0.04) [-0.17, +0.05] |
| meet | 1 | random_forest | pooled | 0.47 (0.41-0.52) [0.37, 0.55] | 22.5 | +0.01 (-0.01 to +0.07) [-0.02, +0.04] | 0.45 (0.35-0.48) [0.35, 0.68] | +0.07 (+0.02 to +0.10) [-0.11, +0.14] |
| meet | 3 | random_forest | pooled | 0.28 (0.25-0.30) [0.21, 0.35] | 32.9 | -0.01 (-0.05 to +0.04) [-0.04, +0.03] | 0.23 (0.17-0.29) [0.14, 0.34] | +0.03 (-0.02 to +0.06) [-0.06, +0.11] |
| meet | 5 | random_forest | pooled | 0.23 (0.20-0.27) [0.15, 0.30] | 31.2 | -0.02 (-0.05 to +0.05) [-0.05, +0.02] | 0.20 (0.12-0.27) [0.10, 0.30] | +0.00 (-0.04 to +0.04) [-0.07, +0.07] |
| meet | 1 | hgb | pooled | 0.44 (0.38-0.48) [0.35, 0.53] | 20.9 | +0.05 (-0.02 to +0.13) [+0.01, +0.09] | 0.42 (0.38-0.44) [0.32, 0.61] | +0.05 (+0.02 to +0.08) [-0.02, +0.16] |
| meet | 3 | hgb | pooled | 0.22 (0.17-0.26) [0.16, 0.28] | 40.3 | -0.01 (-0.09 to +0.02) [-0.05, +0.02] | 0.26 (0.23-0.35) [0.16, 0.36] | +0.04 (-0.02 to +0.08) [-0.03, +0.13] |
| meet | 5 | hgb | pooled | 0.18 (0.13-0.21) [0.11, 0.25] | 42.0 | +0.03 (+0.01 to +0.08) [-0.02, +0.08] | 0.20 (0.12-0.25) [0.11, 0.29] | +0.05 (-0.04 to +0.17) [-0.05, +0.13] |
| teams | 1 | random_forest | in-app | 0.28 (0.24-0.31) [0.24, 0.33] | 49.5 | -- | 0.18 (0.17-0.21) [0.14, 0.25] | -- |
| teams | 3 | random_forest | in-app | 0.24 (0.21-0.26) [0.19, 0.28] | 53.5 | -- | 0.14 (0.11-0.15) [0.10, 0.18] | -- |
| teams | 5 | random_forest | in-app | 0.22 (0.19-0.26) [0.18, 0.26] | 73.9 | -- | 0.13 (0.11-0.15) [0.09, 0.17] | -- |
| teams | 1 | hgb | in-app | 0.31 (0.26-0.36) [0.26, 0.36] | 47.2 | -- | 0.20 (0.18-0.25) [0.16, 0.26] | -- |
| teams | 3 | hgb | in-app | 0.24 (0.21-0.28) [0.20, 0.28] | 66.2 | -- | 0.16 (0.12-0.21) [0.11, 0.20] | -- |
| teams | 5 | hgb | in-app | 0.21 (0.19-0.24) [0.17, 0.25] | 72.2 | -- | 0.14 (0.10-0.18) [0.10, 0.18] | -- |
| teams | 1 | random_forest | transfer | 0.24 (0.21-0.27) [0.18, 0.29] | 17.1 | -0.05 (-0.09 to +0.03) [-0.10, +0.01] | 0.18 (0.16-0.21) [0.13, 0.24] | -0.00 (-0.04 to +0.04) [-0.06, +0.04] |
| teams | 3 | random_forest | transfer | 0.20 (0.15-0.24) [0.15, 0.25] | 20.9 | -0.04 (-0.09 to -0.00) [-0.08, +0.00] | 0.15 (0.12-0.18) [0.11, 0.21] | +0.01 (-0.02 to +0.04) [-0.02, +0.06] |
| teams | 5 | random_forest | transfer | 0.14 (0.11-0.16) [0.10, 0.18] | 28.4 | -0.08 (-0.12 to -0.05) [-0.12, -0.05] | 0.12 (0.10-0.14) [0.08, 0.17] | -0.01 (-0.04 to +0.02) [-0.05, +0.03] |
| teams | 1 | hgb | transfer | 0.22 (0.17-0.25) [0.17, 0.27] | 23.2 | -0.09 (-0.13 to -0.02) [-0.15, -0.04] | 0.16 (0.15-0.17) [0.12, 0.22] | -0.04 (-0.08 to -0.01) [-0.10, +0.01] |
| teams | 3 | hgb | transfer | 0.21 (0.16-0.24) [0.16, 0.25] | 27.7 | -0.03 (-0.12 to -0.00) [-0.08, +0.01] | 0.14 (0.11-0.17) [0.10, 0.18] | -0.02 (-0.07 to +0.02) [-0.07, +0.03] |
| teams | 5 | hgb | transfer | 0.15 (0.12-0.18) [0.10, 0.19] | 22.0 | -0.07 (-0.12 to -0.03) [-0.12, -0.01] | 0.12 (0.10-0.16) [0.08, 0.16] | -0.02 (-0.07 to +0.04) [-0.06, +0.02] |
| teams | 1 | random_forest | pooled | 0.30 (0.28-0.33) [0.25, 0.35] | 49.1 | +0.02 (-0.01 to +0.04) [-0.01, +0.04] | 0.17 (0.16-0.18) [0.12, 0.24] | -0.01 (-0.03 to +0.00) [-0.05, +0.02] |
| teams | 3 | random_forest | pooled | 0.26 (0.25-0.28) [0.21, 0.30] | 57.9 | +0.02 (-0.01 to +0.04) [-0.01, +0.04] | 0.14 (0.10-0.16) [0.10, 0.19] | +0.00 (-0.04 to +0.03) [-0.02, +0.02] |
| teams | 5 | random_forest | pooled | 0.23 (0.22-0.24) [0.18, 0.27] | 60.3 | +0.01 (-0.02 to +0.03) [-0.01, +0.03] | 0.13 (0.10-0.16) [0.09, 0.17] | +0.00 (-0.04 to +0.04) [-0.02, +0.02] |
| teams | 1 | hgb | pooled | 0.30 (0.26-0.33) [0.25, 0.35] | 45.4 | -0.01 (-0.04 to +0.01) [-0.04, +0.01] | 0.21 (0.19-0.24) [0.16, 0.27] | +0.01 (-0.02 to +0.05) [-0.02, +0.04] |
| teams | 3 | hgb | pooled | 0.25 (0.20-0.29) [0.20, 0.29] | 54.1 | +0.01 (-0.01 to +0.02) [-0.02, +0.03] | 0.17 (0.13-0.21) [0.13, 0.21] | +0.01 (-0.02 to +0.04) [-0.01, +0.04] |
| teams | 5 | hgb | pooled | 0.22 (0.21-0.25) [0.18, 0.27] | 68.1 | +0.01 (-0.02 to +0.05) [-0.01, +0.03] | 0.14 (0.10-0.17) [0.10, 0.19] | +0.00 (-0.08 to +0.06) [-0.02, +0.03] |

- **Teams -> Meet fails.** At h = 1 random forest loses 0.22 F1 [-0.29, -0.16] and gradient boosting 0.18
  [-0.25, -0.12] against the in-app model, at about 67 false alarms/hour against 25-27 in-app. The loss holds at
  h = 3 and 5 (CIs exclude 0) and in every draw. A threshold tuned on Teams does not carry over to Meet.
- **Meet -> Teams loses less.** At h = 1 random forest loses 0.05 [-0.10, +0.01], not separable from 0, and runs at
  17 false alarms/hour against 50 in-app; gradient boosting loses 0.09 [-0.15, -0.04]. Recall at 20 false
  alarms/hour does not drop: -0.01 and -0.04, CIs include 0.
- **Pooling: no clear gain.** Pooled minus in-app F1 is between -0.02 and +0.03 for both apps and all horizons,
  with CIs that include 0, except Meet gradient boosting at h = 1 (+0.05 [+0.01, +0.09]). The random-forest Meet
  gain seen in fold draw 0 (+0.07) averages +0.01 [-0.02, +0.04] over five draws.
- **In-app on the union folds.** Meet random forest at h = 1 is 0.45 (0.42-0.48), as in section 7.1. Teams is 0.28
  (0.24-0.31), a little below section 7.1's 0.32 (0.29-0.33): these folds are balanced over the union of both apps'
  profiles, not Teams' alone. The models and threshold rule are the same.
- *Correction:* the fold-draw-0 version of this section said pooling helps Meet at h = 1 for both models (random
  forest +0.07 [+0.01, +0.14]) and that neither Meet -> Teams loss was separable from 0. Over five draws only the
  gradient-boosting pooling gain remains, and the gradient-boosting Meet -> Teams loss is separable from 0. Draw-0
  tables remain in `results/transfer.csv`.

### 8.4 Impairment profiles

The dataset ships no description of the profile ids (folder name `<date>_<app>_f1_..._f7`).
`12_decode_profiles.py` splits them into seven integer fields and correlates each with measured
quantities:

| field | min | median | max | distinct | zero | rho with mean downlink kbps | rho with median fps | rho with onset count | rho with call length |
|---|---|---|---|---|---|---|---|---|---|
| f1 | 12 | 1285 | 12590 | 282 | 0% | +0.63 | +0.72 | -0.09 | +0.01 |
| f2 | 8 | 345 | 9904 | 254 | 0% | +0.58 | +0.68 | -0.07 | +0.02 |
| f3 | 0 | 62 | 1038 | 168 | 1% | -0.03 | -0.14 | +0.28 | -0.02 |
| f4 | 0 | 7 | 909 | 103 | 12% | -0.03 | -0.15 | +0.29 | -0.02 |
| f5 | 0 | 0 | 6 | 5 | 89% | -0.10 | -0.18 | +0.05 | -0.06 |
| f6 | 21 | 43 | 58 | 31 | 0% | -0.07 | -0.04 | -0.01 | +0.41 |
| f7 | 1 | 149 | 300 | 300 | 0% | -0.08 | -0.08 | +0.04 | -0.04 |

Inferred meanings, **not documented by the dataset**:
- **f1 and f2:** throughput-like (mean and spread). They correlate with downlink rate (+0.63, +0.58) and
  median fps (+0.72, +0.68), with each other (+0.91), and f2 <= f1 in 96% of calls.
- **f3 and f4:** latency-like (mean and spread; f4 <= f3 in 99% of calls, correlation +0.85), with weak
  positive correlation with onset count (+0.28, +0.29).
- **f5:** loss-like (0-6, zero in 89% of calls).
- **f6:** unknown (+0.41 with call length).
- **f7:** an index from 1 to 300.

The per-cell results are in section 7.6.

### 8.5 Frame height and bitrate as alternative labels

`13_alt_labels.py` applies the same onset rule to `frameHeight` and `[bytesReceived_in_bits/s]` of the
inbound video track, placed on the same 1 Hz grid by real sample time, and to the current fps (shift 0):

| app | label series | calls | hours | onsets | calls with an onset | onsets/h | onsets within 3 s of an fps onset |
|---|---|---|---|---|---|---|---|
| meet | fps | 299 | 3.14 | 54 | 41 | 17.19 |  |
| meet | frame_height | 299 | 3.14 | 2 | 2 | 0.64 | 0 |
| meet | bitrate_kbps | 299 | 3.14 | 45 | 40 | 14.33 | 35 |
| meet | any of the three | 299 |  |  | 50 |  |  |
| teams | fps | 291 | 4.46 | 127 | 81 | 28.50 |  |
| teams | frame_height | 291 | 4.46 | 88 | 86 | 19.75 | 16 |
| teams | bitrate_kbps | 291 | 4.46 | 189 | 117 | 42.42 | 59 |
| teams | any of the three | 291 |  |  | 138 |  |  |
| webex | fps | 280 | 3.88 | 30 | 21 | 7.74 |  |
| webex | frame_height | 280 | 3.88 | 1 | 1 | 0.26 | 0 |
| webex | bitrate_kbps | 280 | 3.88 | 11 | 8 | 2.84 | 1 |
| webex | any of the three | 280 |  |  | 28 |  |  |

Webex's onsets come from the frame-rate labels, not from resolution or bitrate: it has 1 frame-height onset
and 11 bitrate onsets (1 within 3 s of an fps onset), against 30 frame-rate onsets. Meet's bitrate onsets
overlap its fps onsets most (35 of 45 within 3 s). 23 calls (20 of them Webex) have no `framesPerSecond`
series and are skipped by this script.

### 8.6 Preliminary warning-budget finding (external, not reproduced here)

**Superseded:** replaced by the reproducible analysis of 128 drops in the public MMSys 2024 emulated data
(`FINAL_EXPERIMENTS_RESULTS.md`, R2). Medians there are 0.18 s (delay rise), 0.12 s (receive-rate fall) and 1.38 s
(video-quality drop).

Supplied by the author from a separate preliminary analysis of 24 Microsoft sample calls containing 7
capacity drops. The data and code are **not** in this repository. After a capacity drop, the median
delay was 0.18 s to a queuing-delay rise, 0.42 s to a receive-rate drop and 0.60 s to a video-quality
drop. If this holds, network-visible signs lead the quality drop by only a few tenths of a second,
consistent with the loss of recall from h = 1 to h = 5.

## 9. What traffic looks like before an onset (precursor plots; downlink, shift 1)

Figures: `results/precursors_meet.png` (18 event windows, 70 controls), `results/precursors_teams.png`
(74 and 368) and `results/precursors_webex.png` (16 and 75). Windows must have every second valid with a
label present, so only 18 of Meet's 48 onsets qualify. Controls come from all calls, are matched on time since
call start (+-2 s), and have no onset from 10 s before to 10 s after their end. Values are relative to each
window's first-5-second median.

- **Meet:** in the last 3 s, packet and byte rates are 0.78-0.89 and mean inter-arrival time 1.24-1.33,
  against controls at 1.15-1.33 and 1.01.
- **Teams:** a slide over the last 3 s; in the last second byte rate is 0.81 and packet rate 0.85, against
  controls at 0.99 and 1.05; inter-arrival time 1.33 against 1.03.
- **Webex:** no drop. Event windows sit *above* controls in the last 3 s (byte and packet rate 1.07-1.13
  against 1.00-1.02), consistent with the gallery (section 3.1): Webex freezes are not preceded by a visible
  traffic drop, although the models do find a signal (sections 7.1 and 7.4).
- Windows from one call are not independent; with 16-18 event windows, Meet and Webex means are noisy.

## 10. Corrections to earlier reports

Three corrections each changed every number (details and dates in `CHANGELOG.md`, versions in `TIMELINE.md`):

1. **Scoring was not one-to-one.** One alarm could credit several onsets and duplicate alarms were silently
   ignored, while I had described the rule as one-to-one. Scoring is now strictly one-to-one with the
   recovery mask.
2. **Direction and label timing.** (a) Hashed IP addresses meant every packet was counted as downlink, so all
   features mixed both directions and the "uplink" features were zero. (b) The frame-rate label dropped the
   seconds Chrome did not report, mostly freezes, and shifted later labels earlier. (c) No alignment
   calibration had been done. Fixes: client identification with a peer-count tie-break, a counter-based frame
   rate on the full grid, and a calibrated 1 s shift.
3. **Label sample spacing (this report).** The counter-based frame rate divided by the *mean* sample spacing, so
   late stats samples created spurious drops. It now divides by each sample's real spacing and leaves seconds
   without a sample missing. Onsets fell from 74 / 136 / 44 to 48 / 125 / 27 (Meet / Teams / Webex, shift 1);
   Earlier versions were computed for fold draw 0 only; in that draw Meet h = 1 random forest F1 moved from 0.43
   to 0.50, Teams 0.31 to 0.33 and Webex (best model) 0.34 to 0.30, all within the previous CIs. The current
   five-draw means are 0.45 (Meet random forest), 0.32 (Teams random forest) and 0.34 (Webex gradient boosting).

Other corrections:
- **Headline numbers were single fold draws.** The tables reported fold draw 0, which for Meet random forest
  turned out to be the highest of five draws (0.50 against a mean of 0.45). Headline F1, recall at 20 false
  alarms/hour and lead-time shares are now the mean across five draws, with the range across draws and a CI
  for the mean. The secondary analyses were rerun the same way, and three draw-0 claims changed: the label-shift
  step from 0 to 1 s is not small for Meet (0.09 over five draws; section 7.8); the Teams loss effect
  (0.25 vs 0.49 warned >= 1 s in draw 0) shrinks to 0.39 vs 0.46 and changes sign in one draw (section 7.6);
  and the random-forest pooling gain for Meet (+0.07 in draw 0) averages +0.01 with a CI including 0 (section 8.3).
- Teams' traffic rule "beating" the learned models (five random splits) was a tie under pooled CV.
- A first Teams CV run had unbalanced folds and was discarded.
- The precursor controls used to come only from calls with an onset; they are now drawn from all calls
  and time-matched.
- The median lead time was previously quoted as evidence of early warning; rate-matched random alarms show
  similar medians (section 7.5), so only the share of onsets warned ahead is used now.
- The RTP-versus-IP/UDP comparison has been dropped from the report: RTP fields are usable in almost no call.

## 11. Limitations and open items

- **Small samples:** 48 / 125 / 27 onsets; Webex rests on 21 calls with an onset and holds only for 2 s event
  definitions. Several method differences are not resolvable.
- **Fold-draw variance.** Meet random forest h = 1 F1 ranges 0.36-0.50 over five fold draws (Webex 0.29-0.38,
  Teams 0.29-0.33). Headline numbers average five draws, but five draws is still few, and a single draw's
  bootstrap CI understates the uncertainty. Variants, shifts, estimator, transfer and the impairment split
  are also five-draw means. Feature importance and the Teams recovery-tail check use draw 0 only, which for Meet
  is the top of the range. Three draw-0 findings did not survive five draws (the small shift 0 -> 1 step, the
  Teams loss effect, the random-forest pooling gain for Meet; section 10).
- **One dataset,** in-lab, emulated impairments with fixed per-call settings; step vs gradual impairments
  cannot be separated from the profile ids.
- **Meet's direction and alignment are the least certain:** weak lag-0 agreement with the label bitrate,
  wider offset spread, and 52 calls where downlink does not track the label bitrate better than uplink.
- **Labels:** about 1% of samples have no recoverable real spacing and share the remaining time; a few gallery
  onsets rest on sparse samples. A missing label second breaks the 2 s persistence, so a drop with a missing
  sample in its middle can go undetected (how often this happens was not measured).
- **Profile meanings are inferred** (section 8.4).
- `StratifiedGroupKFold` with an inner split, repo restructure and `config.yaml` were not done.
- The calibration fixes the convention offset but not per-call variation.

## 12. Reproducing

```
python -m unittest discover -s tests -v
python 15_direction_check.py --manifest manifest.csv                     # client, direction check, offset calibration
python 16_build_caches.py --manifest manifest.csv --cache <cache>        # <cache>_down, _up, _both
python 17_onset_audit_corrected.py --manifest manifest.csv --cache <cache>
python 19_onset_gallery.py --manifest manifest.csv --cache <cache>
python 05_cv_eval.py --manifest manifest.csv --app <app> --dataset in_lab --variant down --label-shift 1 --repeats 2 --boot 1000 --out results/ --cache <cache>
    (and --label-shift 0 / 2; --variant up / both into results/var_up, results/var_both;
     --drop-tail-onsets --repeats 1 for the recovery-tail sensitivity;
     Meet --repeats 5 --out results/repeats5/, with and without --drop-tail-onsets, for the fold-draw spread)
python 20_lead_impairment.py --manifest manifest.csv --app <app> --cache <cache> --variant down --label-shift 1
python 21_multi_draw.py --manifest manifest.csv --app <app> --cache <cache> --draw <r>     (r = 0..4, each app)
python 21_multi_draw.py --combine --apps meet teams webex --draws 5                       # headline tables
python 21_multi_draw.py ... --label-shift 0 --out results/md_shift0   (and 2 / md_shift2; --variant up / both into
    results/md_up, results/md_both; each --draw 0..4, then --combine with the same --out)
python 20_lead_impairment.py ... --draw <r>        (r = 1..4; draw 0 is the run above)
python 10_estimator_baseline.py ... --draw <r>     (r = 0..4, each app; also 11_transfer.py ... --draw <r>)
python 22_combine_draws.py --draws 5 --what estimator transfer impairment                 # secondary five-draw tables
python 02_threshold_sweep.py --manifest manifest.csv --out results/ --cache <cache> --variant down --label-shift 1
python 08_lag_table.py --manifest manifest.csv --cache <cache> --variant down     (and --max-lag 10 --name lag_table_pm10.csv)
python 14_traffic_rule_diag.py --manifest manifest.csv --cache <cache> --variant down --label-shift 1
python 04_precursors.py --manifest manifest.csv --app <app> --dataset in_lab --out results --cache <cache> --variant down --label-shift 1
python 09_feature_importance.py --manifest manifest.csv --cache <cache> --app meet --h 1 --variant down --label-shift 1
python 10_estimator_baseline.py --manifest manifest.csv --cache <cache> --app <app> --variant down --label-shift 1
python 11_transfer.py --manifest manifest.csv --cache <cache> --variant down --shift-meet 1 --shift-teams 1
python 12_decode_profiles.py --manifest manifest.csv --cache <cache> --variant both
python 13_alt_labels.py --manifest manifest.csv
python 06_make_tables.py results
python 07_build_report.py
```

Each run writes a `*_meta.json` (arguments, seeds, constants, library versions, git commit or `no-commit`).
Seeds: folds and random scores `2000 + draw`, bootstrap `12345`, permutations `7 + draw`, gallery `42`.
