# Early warning of video-call quality degradation from encrypted traffic: results on the vcaml in-lab data

Status: 2026-10-16. This replaces the earlier `FINAL_REPORT.md` and `PROGRESS_REPORT.md`. Tables are
generated from the saved result files by `07_build_report.py` (nothing in a table is typed by hand);
prose numbers were checked against those tables. The evaluation was redone with grouped 5-fold
cross-validation, and several earlier conclusions changed (section 9).

## 1. Summary

**Question.** Can a passive observer who sees only packet sizes and timing warn 1, 3 or 5 seconds
before the received frame rate drops sharply? Onset = received fps <= 0.6 x baseline for >= 2
consecutive seconds (baseline = median of the previous 10 non-degraded seconds; first 10 s skipped;
baselines under 10 fps excluded). A warning at second s counts for an onset at t if h <= t - s <= 10.

**What we can defend** (vcaml in-lab data; 299 Meet calls with 60 onsets, 291 Teams calls with 69
onsets; pooled out-of-fold results; 95% CIs from a call-level bootstrap):

- **Meet: a real early-warning signal exists, but it is modest and the 1-second number depends on
  label alignment.** With unshifted labels, gradient boosting reaches event-F1 0.54 [0.45, 0.62] and
  random forest 0.50 [0.39, 0.60] at about 18 false alarms/hour (a second repeat with new folds gives
  0.50-0.54 and 0.50-0.52). Random scores fired at the same number of alarms score F1 0.01-0.03. At a
  fixed 20 false alarms/hour (read off the pooled score curve) random forest recalls 0.62 [0.46, 0.73]
  of onsets and gradient boosting 0.48 [0.39, 0.71]. At the 20/hour validation budget (realised 14-16
  false alarms/hour) they warn 50-55% of onsets at least 1 s ahead and 18-25% at least 5 s ahead.
  But the traffic changes 1-3 s before the fps label in 216 of 297 Meet calls (section 7.4), and when
  the labels are moved 1 s and 2 s earlier the 1-second F1 falls to 0.40 and 0.35 (random forest) and
  0.39 and 0.30 (gradient boosting); recall at 20 false alarms/hour falls to 0.40 and 0.33 for random
  forest, where random scores are near 0. The realistic Meet 1-second F1 is roughly 0.3-0.5.
- **Meet: tree models beat logistic regression and the simple traffic rule at matched
  false-alarm rate** (h = 1, recall at 20 false alarms/h: random forest 0.62, gradient boosting 0.48,
  logistic regression 0.28, traffic rule 0.00). The paired differences in recall at 20/h and in F1
  exclude zero for both tree models against both others; random forest versus gradient boosting is not
  separable (F1 difference -0.04 [-0.12, +0.03]). The traffic rule reaches recall 0.63 only by firing
  66 false alarms/hour.
- **Teams: weak, and no method stands out.** At h = 1 all four real methods have F1 0.22-0.25 with
  overlapping CIs and every paired F1 difference between them contains 0; recall at 20 false
  alarms/hour is 0.19-0.25. They do beat rate-matched random (F1 +0.13 to +0.17, CIs exclude 0), so a
  weak signal exists, but at 32-48 false alarms/hour. At the 20/hour budget only 10-23% of onsets are
  warned at least 1 s ahead (realised 8.9-18.2 false alarms/hour). Results barely change with label
  shift.
- **Longer horizons are much harder** for both apps (Meet random forest recall at 20 false
  alarms/h: 0.62 at h = 1, 0.35 at h = 3, 0.23 at h = 5; F1 0.50, 0.42, 0.24).
- **These numbers are lower than an earlier draft's** (Meet random forest h = 1 F1 was 0.69) because
  the earlier scoring was not one-to-one (section 9). Rerunning one-to-one matching with the old
  degraded-period mask gives 0.56, and the 0.8x-recovery mask gives 0.50, so most of the drop is the
  matching correction. (Single-repeat attribution run; other methods and horizons move by 0.05 or less
  between masks, mostly within noise.)
- **The real-world data cannot be used with this onset definition.** Its clips are <= 29 s and are
  not contiguous (section 4).
- **Webex** has 2 onsets in 300 in-lab calls and is out of scope.

## 2. Data and setup

- Data: vcaml in-lab (893 calls: Meet 300, Teams 293, Webex 300) and real-world (3661 calls), 4554
  calls in `manifest.csv`; 118 packet captures have no label file in the release. 738 calls fail to
  load, almost all because the capture has no inbound-video stat (audio-only or truncated).
- Data and the per-call feature cache live outside the repo (`Downloads\vcaml_data`,
  `Downloads\vcaml_cache`); pass `--cache` on every script.
- Fixes to the original adapter code are in `CHANGELOG.md`. The two that mattered: the WebRTC label
  parser matched "inbound" in a key name where the files carry it in a `statsType` field (it found
  nothing on any call), and `best_lag` crashed on calls shorter than its search window.

## 3. Audit

| dataset | app | calls listed | calls loaded | hours | RTP ok (>=90% of packets) | events | calls with event |
|---|---|---|---|---|---|---|---|
| in_lab | meet | 300 | 299 | 3.05 | 0% | 60 | 46 |
| in_lab | teams | 293 | 291 | 4.12 | 23% | 69 | 52 |
| in_lab | webex | 300 | 300 | 3.83 | 0% | 2 | 2 |
| real_world | meet | 550 | 540 | 2.52 | 0% | 1 | 1 |
| real_world | teams | 604 | 399 | 2.09 | 0% | 0 | 0 |
| real_world | webex | 2507 | 1987 | 9.58 | 0% | 3 | 3 |

In-lab Meet and Teams are the only app/dataset pairs with >= 20 calls containing an event, so they
are the only ones analysed. RTP fields are usable (>= 90% of downlink packets) in almost no call, and
the RTP-versus-IP/UDP comparison was **not** re-run under the new evaluation (section 9).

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
consecutive clip pairs within a client folder does the next clip start within 5 s of the previous
one ending; the median gap is about 30 min (Webex) to 1.5-2 h (Meet, Teams). The clips cannot be
stitched into calls long enough to contain onsets.

## 5. Event-definition sweep

Events per hour under variants of the definition (this table pools in-lab and real-world calls per
app, so real-world's near-zero contribution dilutes it):

| variant | meet events/h | teams events/h | webex events/h |
|---|---|---|---|
| rel drop>=30%, 2s | 13.82 | 17.24 | 0.45 |
| rel drop>=30%, 3s | 10.77 | 12.56 | 0.15 |
| rel drop>=40%, 2s | 10.95 | 11.12 | 0.37 |
| rel drop>=40%, 3s | 7.36 | 6.77 | 0.07 |
| rel drop>=50%, 2s | 7.54 | 7.09 | 0.30 |
| rel drop>=50%, 3s | 4.49 | 4.67 | 0.07 |
| fixed <15 fps, 2s | 16.52 | 18.85 | 0.30 |
| fixed <15 fps, 3s | 12.75 | 10.31 | 0.22 |

Meet and Teams yield events under every variant; Webex stays under 1 per hour under all of them.

## 6. Evaluation protocol (script `05_cv_eval.py`)

- **Folds:** grouped 5-fold over groups (in-lab: impairment-profile id, which equals the call within
  an app; 300 profiles are each shared by 2-3 calls across apps), balanced by onset count and call
  count. Test = fold k, validation = fold k+1, training = the other three. Every call is tested
  exactly once, so all 60 (Meet) and 69 (Teams) onsets are scored on pooled predictions.
  *Deviation from the plan:* not `StratifiedGroupKFold` with a 20% inner validation split.
- **Features:** causal per-second downlink and uplink packet statistics (rates, sizes, inter-arrival
  statistics, burst counts) plus 3- and 5-second context. A unit test (`tests/test_causal.py`)
  confirms features at second s do not change when later packets are replaced.
- **Methods:** logistic regression, random forest, gradient boosting, a non-learning traffic rule
  (relative byte-rate drop), random scores, and a majority baseline that never alarms. One model per
  horizon h, trained to predict "an onset occurs between h and 10 s ahead".
- **Alarms and scoring:** an alarm starts a 5 s cooldown. Alarms in the first 10 s, or while the call is
  already in a degraded episode, are not scored and those seconds leave the monitored hours; an episode
  runs from the onset until fps is back above 0.8 x the baseline at that onset. Matching is strictly
  one-to-one: onsets are taken in time order and each is credited by the earliest unused alarm in
  [t-10, t-h]. Unmatched alarms are false. Alarms that sit in the window of an onset another alarm
  already credited ("duplicates") count as false in the main columns, and a second false-alarm rate with
  duplicates ignored is reported next to it.
- **Thresholds.** `valF1`: maximise event-F1 on the validation fold, ties broken toward fewer false
  alarms. **Fixed-false-alarm comparison**: recall read off the pooled out-of-fold score curve at
  5/10/20 false alarms per hour; this is threshold-free (an oracle read-out, not a deployable
  operating point).
- **Random baselines.** "random" fires random scores at a validation-tuned threshold (it fires a lot).
  The fairer control, "rate-matched random", fires random scores at the same number of alarms as the
  method it is compared with, per fold (only the alarm count is used, never labels).
- **Confidence intervals:** call-level bootstrap, 1,000 resamples, identical resampling for every
  method so differences are paired. Onsets within a call are not independent.
- **Label shift:** "shift S" means the label at second t is the original fps at t + S, i.e. labels
  moved S s earlier relative to the packets. Shifts 0, 1, 2 were fixed in advance.

## 7. Results

### 7.1 Meet

299 calls, 60 onsets; commit `no-commit` (dirty); repeats 2.

Threshold = max event-F1 on the validation fold. One-to-one matching; duplicate alarms (extra alarms in the window of an already-credited onset) count as false in the main columns and are ignored in the last FA/h column.

| h (s) | method | warned | onsets | false alarms | precision | recall | F1 | FA/h | FA/h (dups ignored) | median lead (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | random | 21 | 60 | 417 | 0.05 [0.03, 0.07] | 0.35 [0.24, 0.48] | 0.08 [0.06, 0.12] | 201.9 | 201.5 | 5.00 |
| 1 | traffic_change | 38 | 60 | 137 | 0.22 [0.15, 0.28] | 0.63 [0.51, 0.77] | 0.32 [0.24, 0.40] | 66.3 | 63.0 | 3.00 |
| 1 | logreg | 30 | 60 | 81 | 0.27 [0.19, 0.37] | 0.50 [0.37, 0.64] | 0.35 [0.26, 0.45] | 39.2 | 37.3 | 3.50 |
| 1 | random_forest | 32 | 60 | 37 | 0.46 [0.35, 0.58] | 0.53 [0.40, 0.67] | 0.50 [0.39, 0.60] | 17.9 | 16.0 | 3.00 |
| 1 | hgb | 36 | 60 | 38 | 0.49 [0.38, 0.59] | 0.60 [0.49, 0.73] | 0.54 [0.45, 0.62] | 18.4 | 14.5 | 4.00 |
| 3 | random | 15 | 60 | 332 | 0.04 [0.02, 0.06] | 0.25 [0.15, 0.37] | 0.07 [0.04, 0.11] | 160.8 | 160.8 | 5.00 |
| 3 | traffic_change | 23 | 60 | 196 | 0.11 [0.07, 0.15] | 0.38 [0.27, 0.50] | 0.16 [0.11, 0.22] | 94.9 | 93.9 | 6.00 |
| 3 | logreg | 23 | 60 | 91 | 0.20 [0.13, 0.28] | 0.38 [0.28, 0.50] | 0.26 [0.18, 0.34] | 44.1 | 44.1 | 5.00 |
| 3 | random_forest | 28 | 60 | 44 | 0.39 [0.28, 0.51] | 0.47 [0.36, 0.58] | 0.42 [0.32, 0.53] | 21.3 | 20.8 | 6.00 |
| 3 | hgb | 24 | 60 | 50 | 0.32 [0.23, 0.43] | 0.40 [0.29, 0.53] | 0.36 [0.26, 0.46] | 24.2 | 22.8 | 5.00 |
| 5 | random | 15 | 60 | 503 | 0.03 [0.02, 0.04] | 0.25 [0.14, 0.37] | 0.05 [0.03, 0.08] | 243.6 | 243.6 | 7.00 |
| 5 | traffic_change | 19 | 60 | 203 | 0.09 [0.05, 0.12] | 0.32 [0.22, 0.42] | 0.13 [0.09, 0.18] | 98.3 | 98.3 | 7.00 |
| 5 | logreg | 9 | 60 | 61 | 0.13 [0.06, 0.21] | 0.15 [0.07, 0.24] | 0.14 [0.06, 0.22] | 29.5 | 29.5 | 7.00 |
| 5 | random_forest | 18 | 60 | 69 | 0.21 [0.13, 0.29] | 0.30 [0.20, 0.42] | 0.24 [0.16, 0.33] | 33.4 | 33.4 | 7.00 |
| 5 | hgb | 15 | 60 | 79 | 0.16 [0.09, 0.23] | 0.25 [0.15, 0.36] | 0.19 [0.12, 0.27] | 38.3 | 38.3 | 8.00 |

Random scores fired at each method's own alarm count (per fold, label-free), compared with that method at its validation threshold.

| h (s) | method | alarms | recall | rate-matched random recall | F1 | rate-matched random F1 | F1 difference |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | 175 | 0.63 [0.51, 0.77] | 0.22 [0.12, 0.33] | 0.32 [0.24, 0.40] | 0.11 [0.06, 0.16] | +0.21 [+0.13, +0.30] |
| 1 | logreg | 111 | 0.50 [0.37, 0.64] | 0.12 [0.04, 0.20] | 0.35 [0.26, 0.45] | 0.08 [0.03, 0.14] | +0.27 [+0.18, +0.37] |
| 1 | random_forest | 69 | 0.53 [0.40, 0.67] | 0.03 [0.00, 0.09] | 0.50 [0.39, 0.60] | 0.03 [0.00, 0.08] | +0.47 [+0.35, +0.59] |
| 1 | hgb | 74 | 0.60 [0.49, 0.73] | 0.02 [0.00, 0.06] | 0.54 [0.45, 0.62] | 0.01 [0.00, 0.05] | +0.52 [+0.43, +0.61] |
| 3 | traffic_change | 219 | 0.38 [0.27, 0.50] | 0.18 [0.09, 0.28] | 0.16 [0.11, 0.22] | 0.08 [0.04, 0.12] | +0.09 [+0.03, +0.15] |
| 3 | logreg | 114 | 0.38 [0.28, 0.50] | 0.10 [0.03, 0.17] | 0.26 [0.18, 0.34] | 0.07 [0.02, 0.12] | +0.20 [+0.11, +0.28] |
| 3 | random_forest | 72 | 0.47 [0.36, 0.58] | 0.02 [0.00, 0.06] | 0.42 [0.32, 0.53] | 0.02 [0.00, 0.05] | +0.41 [+0.31, +0.51] |
| 3 | hgb | 74 | 0.40 [0.29, 0.53] | 0.02 [0.00, 0.06] | 0.36 [0.26, 0.46] | 0.01 [0.00, 0.05] | +0.34 [+0.24, +0.45] |
| 5 | traffic_change | 222 | 0.32 [0.22, 0.42] | 0.15 [0.07, 0.26] | 0.13 [0.09, 0.18] | 0.06 [0.03, 0.11] | +0.07 [+0.01, +0.13] |
| 5 | logreg | 70 | 0.15 [0.07, 0.24] | 0.02 [0.00, 0.06] | 0.14 [0.06, 0.22] | 0.02 [0.00, 0.05] | +0.12 [+0.04, +0.21] |
| 5 | random_forest | 87 | 0.30 [0.20, 0.42] | 0.02 [0.00, 0.06] | 0.24 [0.16, 0.33] | 0.01 [0.00, 0.04] | +0.23 [+0.15, +0.31] |
| 5 | hgb | 94 | 0.25 [0.15, 0.36] | 0.03 [0.00, 0.09] | 0.19 [0.12, 0.27] | 0.03 [0.00, 0.07] | +0.17 [+0.08, +0.25] |

Paired differences between methods (same bootstrap resamples); a CI that excludes 0 means the data separate the two methods.

| h (s) | A - B | F1 difference | recall@5 FA/h difference | recall@10 FA/h difference | recall@20 FA/h difference |
|---|---|---|---|---|---|
| 1 | traffic_change - logreg | -0.03 [-0.11, +0.05] | -0.07 [-0.20, +0.00] | -0.20 [-0.33, -0.08] | -0.28 [-0.40, -0.18] |
| 1 | traffic_change - random_forest | -0.17 [-0.27, -0.08] | -0.37 [-0.58, -0.23] | -0.52 [-0.65, -0.37] | -0.62 [-0.73, -0.46] |
| 1 | traffic_change - hgb | -0.21 [-0.30, -0.14] | -0.35 [-0.56, -0.11] | -0.47 [-0.62, -0.35] | -0.48 [-0.71, -0.39] |
| 1 | logreg - random_forest | -0.15 [-0.24, -0.06] | -0.30 [-0.51, -0.13] | -0.32 [-0.48, -0.17] | -0.33 [-0.45, -0.18] |
| 1 | logreg - hgb | -0.19 [-0.26, -0.11] | -0.28 [-0.48, -0.04] | -0.27 [-0.44, -0.12] | -0.20 [-0.43, -0.10] |
| 1 | random_forest - hgb | -0.04 [-0.12, +0.03] | +0.02 [-0.12, +0.25] | +0.05 [-0.07, +0.14] | +0.13 [-0.06, +0.20] |
| 3 | traffic_change - logreg | -0.10 [-0.17, -0.03] | -0.05 [-0.12, +0.00] | -0.08 [-0.18, -0.02] | -0.20 [-0.29, -0.09] |
| 3 | traffic_change - random_forest | -0.26 [-0.36, -0.18] | -0.13 [-0.33, -0.03] | -0.28 [-0.44, -0.16] | -0.35 [-0.54, -0.25] |
| 3 | traffic_change - hgb | -0.19 [-0.29, -0.10] | -0.05 [-0.28, +0.00] | -0.23 [-0.36, -0.11] | -0.27 [-0.41, -0.16] |
| 3 | logreg - random_forest | -0.16 [-0.27, -0.05] | -0.08 [-0.28, +0.02] | -0.20 [-0.35, -0.06] | -0.15 [-0.34, -0.06] |
| 3 | logreg - hgb | -0.09 [-0.19, -0.01] | +0.00 [-0.24, +0.08] | -0.15 [-0.27, +0.00] | -0.07 [-0.23, +0.04] |
| 3 | random_forest - hgb | +0.07 [-0.02, +0.15] | +0.08 [-0.11, +0.23] | +0.05 [-0.05, +0.18] | +0.08 [-0.01, +0.25] |
| 5 | traffic_change - logreg | -0.00 [-0.08, +0.07] | -0.02 [-0.10, +0.00] | -0.07 [-0.13, +0.00] | -0.13 [-0.22, -0.05] |
| 5 | traffic_change - random_forest | -0.11 [-0.17, -0.06] | -0.03 [-0.17, +0.00] | -0.13 [-0.30, -0.04] | -0.23 [-0.34, -0.14] |
| 5 | traffic_change - hgb | -0.06 [-0.12, +0.00] | -0.05 [-0.11, +0.00] | -0.07 [-0.22, +0.00] | -0.22 [-0.32, -0.11] |
| 5 | logreg - random_forest | -0.11 [-0.19, -0.02] | -0.02 [-0.15, +0.07] | -0.07 [-0.23, +0.03] | -0.10 [-0.21, -0.02] |
| 5 | logreg - hgb | -0.06 [-0.15, +0.03] | -0.03 [-0.10, +0.06] | +0.00 [-0.15, +0.07] | -0.08 [-0.19, +0.02] |
| 5 | random_forest - hgb | +0.05 [-0.02, +0.12] | -0.02 [-0.07, +0.11] | +0.07 [-0.04, +0.18] | +0.02 [-0.09, +0.13] |

Recall at a fixed false-alarm rate, read off the pooled out-of-fold score curve (threshold-free; not a deployable operating point).

| h (s) | method | recall @ 5 FA/h | recall @ 10 FA/h | recall @ 20 FA/h |
|---|---|---|---|---|
| 1 | random | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.03] |
| 1 | traffic_change | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random +0.00 [-0.03, +0.00]) |
| 1 | logreg | 0.07 [0.00, 0.20] (vs random +0.07 [+0.00, +0.20]) | 0.20 [0.08, 0.33] (vs random +0.20 [+0.08, +0.33]) | 0.28 [0.18, 0.40] (vs random +0.28 [+0.17, +0.40]) |
| 1 | random_forest | 0.37 [0.23, 0.58] (vs random +0.37 [+0.23, +0.58]) | 0.52 [0.37, 0.65] (vs random +0.52 [+0.37, +0.65]) | 0.62 [0.46, 0.73] (vs random +0.62 [+0.46, +0.73]) |
| 1 | hgb | 0.35 [0.11, 0.56] (vs random +0.35 [+0.11, +0.56]) | 0.47 [0.35, 0.62] (vs random +0.47 [+0.35, +0.62]) | 0.48 [0.39, 0.71] (vs random +0.48 [+0.38, +0.71]) |
| 3 | random | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.03] |
| 3 | traffic_change | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random +0.00 [-0.03, +0.00]) |
| 3 | logreg | 0.05 [0.00, 0.12] (vs random +0.05 [+0.00, +0.12]) | 0.08 [0.02, 0.18] (vs random +0.08 [+0.02, +0.18]) | 0.20 [0.09, 0.29] (vs random +0.20 [+0.09, +0.29]) |
| 3 | random_forest | 0.13 [0.03, 0.33] (vs random +0.13 [+0.03, +0.33]) | 0.28 [0.16, 0.44] (vs random +0.28 [+0.16, +0.44]) | 0.35 [0.25, 0.54] (vs random +0.35 [+0.24, +0.54]) |
| 3 | hgb | 0.05 [0.00, 0.28] (vs random +0.05 [+0.00, +0.28]) | 0.23 [0.11, 0.36] (vs random +0.23 [+0.11, +0.36]) | 0.27 [0.16, 0.41] (vs random +0.27 [+0.16, +0.41]) |
| 5 | random | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 5 | traffic_change | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) |
| 5 | logreg | 0.02 [0.00, 0.10] (vs random +0.02 [+0.00, +0.10]) | 0.07 [0.00, 0.13] (vs random +0.07 [+0.00, +0.13]) | 0.13 [0.05, 0.22] (vs random +0.13 [+0.05, +0.22]) |
| 5 | random_forest | 0.03 [0.00, 0.17] (vs random +0.03 [+0.00, +0.17]) | 0.13 [0.04, 0.30] (vs random +0.13 [+0.04, +0.30]) | 0.23 [0.14, 0.34] (vs random +0.23 [+0.14, +0.34]) |
| 5 | hgb | 0.05 [0.00, 0.11] (vs random +0.05 [+0.00, +0.11]) | 0.07 [0.00, 0.22] (vs random +0.07 [+0.00, +0.22]) | 0.22 [0.11, 0.32] (vs random +0.22 [+0.11, +0.32]) |

Operating curves: `results/cv_in_lab_meet_curves.png`. Lead time at the 20 false-alarms/hour
validation budget (h = 1 model):

| method | realised FA/h | warned >= 1 s ahead | >= 3 s | >= 5 s | >= 7 s |
|---|---|---|---|---|---|
| traffic_change | 8.7 | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| logreg | 22.3 | 0.32 [0.21, 0.43] | 0.17 [0.07, 0.27] | 0.10 [0.03, 0.19] | 0.05 [0.00, 0.11] |
| random_forest | 14.0 | 0.50 [0.37, 0.64] | 0.33 [0.22, 0.45] | 0.18 [0.09, 0.28] | 0.13 [0.05, 0.22] |
| hgb | 16.0 | 0.55 [0.43, 0.69] | 0.37 [0.25, 0.51] | 0.25 [0.15, 0.36] | 0.15 [0.06, 0.24] |
| random | 6.3 | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |

### 7.2 Teams

291 calls, 69 onsets; commit `no-commit` (dirty); repeats 2.

Threshold = max event-F1 on the validation fold. One-to-one matching; duplicate alarms (extra alarms in the window of an already-credited onset) count as false in the main columns and are ignored in the last FA/h column.

| h (s) | method | warned | onsets | false alarms | precision | recall | F1 | FA/h | FA/h (dups ignored) | median lead (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | random | 12 | 69 | 255 | 0.04 [0.02, 0.07] | 0.17 [0.09, 0.28] | 0.07 [0.04, 0.11] | 81.2 | 81.2 | 5.00 |
| 1 | traffic_change | 32 | 69 | 151 | 0.17 [0.12, 0.23] | 0.46 [0.35, 0.60] | 0.25 [0.19, 0.32] | 48.1 | 45.9 | 5.00 |
| 1 | logreg | 29 | 69 | 146 | 0.17 [0.11, 0.22] | 0.42 [0.30, 0.56] | 0.24 [0.17, 0.31] | 46.5 | 45.2 | 4.00 |
| 1 | random_forest | 22 | 69 | 101 | 0.18 [0.12, 0.25] | 0.32 [0.21, 0.44] | 0.23 [0.16, 0.31] | 32.2 | 31.5 | 4.00 |
| 1 | hgb | 24 | 69 | 130 | 0.16 [0.10, 0.21] | 0.35 [0.24, 0.46] | 0.22 [0.15, 0.28] | 41.4 | 40.1 | 6.00 |
| 3 | random | 16 | 69 | 401 | 0.04 [0.02, 0.06] | 0.23 [0.14, 0.34] | 0.07 [0.04, 0.09] | 127.7 | 127.7 | 6.50 |
| 3 | traffic_change | 31 | 69 | 225 | 0.12 [0.08, 0.16] | 0.45 [0.34, 0.56] | 0.19 [0.13, 0.25] | 71.6 | 70.4 | 6.00 |
| 3 | logreg | 30 | 69 | 271 | 0.10 [0.07, 0.14] | 0.43 [0.32, 0.57] | 0.16 [0.11, 0.21] | 86.3 | 85.0 | 6.00 |
| 3 | random_forest | 25 | 69 | 182 | 0.12 [0.08, 0.17] | 0.36 [0.25, 0.48] | 0.18 [0.12, 0.24] | 58.0 | 55.7 | 7.00 |
| 3 | hgb | 28 | 69 | 221 | 0.11 [0.07, 0.15] | 0.41 [0.30, 0.52] | 0.18 [0.12, 0.23] | 70.4 | 69.7 | 7.00 |
| 5 | random | 12 | 69 | 414 | 0.03 [0.01, 0.05] | 0.17 [0.10, 0.27] | 0.05 [0.03, 0.07] | 131.8 | 131.8 | 7.00 |
| 5 | traffic_change | 28 | 69 | 295 | 0.09 [0.06, 0.12] | 0.41 [0.30, 0.52] | 0.14 [0.10, 0.19] | 93.9 | 93.9 | 7.00 |
| 5 | logreg | 29 | 69 | 286 | 0.09 [0.06, 0.13] | 0.42 [0.29, 0.54] | 0.15 [0.10, 0.21] | 91.1 | 91.1 | 8.00 |
| 5 | random_forest | 16 | 69 | 175 | 0.08 [0.05, 0.12] | 0.23 [0.14, 0.32] | 0.12 [0.08, 0.17] | 55.7 | 55.7 | 6.00 |
| 5 | hgb | 18 | 69 | 245 | 0.07 [0.04, 0.10] | 0.26 [0.16, 0.35] | 0.11 [0.06, 0.15] | 78.0 | 78.0 | 7.50 |

Random scores fired at each method's own alarm count (per fold, label-free), compared with that method at its validation threshold.

| h (s) | method | alarms | recall | rate-matched random recall | F1 | rate-matched random F1 | F1 difference |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | 183 | 0.46 [0.35, 0.60] | 0.14 [0.07, 0.23] | 0.25 [0.19, 0.32] | 0.08 [0.04, 0.13] | +0.17 [+0.10, +0.24] |
| 1 | logreg | 175 | 0.42 [0.30, 0.56] | 0.14 [0.07, 0.24] | 0.24 [0.17, 0.31] | 0.08 [0.04, 0.13] | +0.16 [+0.08, +0.23] |
| 1 | random_forest | 123 | 0.32 [0.21, 0.44] | 0.09 [0.03, 0.16] | 0.23 [0.16, 0.31] | 0.06 [0.02, 0.11] | +0.17 [+0.09, +0.25] |
| 1 | hgb | 154 | 0.35 [0.24, 0.46] | 0.13 [0.06, 0.22] | 0.22 [0.15, 0.28] | 0.08 [0.04, 0.13] | +0.13 [+0.07, +0.20] |
| 3 | traffic_change | 256 | 0.45 [0.34, 0.56] | 0.12 [0.05, 0.20] | 0.19 [0.13, 0.25] | 0.05 [0.02, 0.08] | +0.14 [+0.08, +0.21] |
| 3 | logreg | 301 | 0.43 [0.32, 0.57] | 0.14 [0.06, 0.24] | 0.16 [0.11, 0.21] | 0.05 [0.03, 0.09] | +0.11 [+0.06, +0.16] |
| 3 | random_forest | 207 | 0.36 [0.25, 0.48] | 0.14 [0.07, 0.24] | 0.18 [0.12, 0.24] | 0.07 [0.04, 0.11] | +0.11 [+0.05, +0.17] |
| 3 | hgb | 249 | 0.41 [0.30, 0.52] | 0.12 [0.05, 0.19] | 0.18 [0.12, 0.23] | 0.05 [0.02, 0.09] | +0.13 [+0.07, +0.18] |
| 5 | traffic_change | 323 | 0.41 [0.30, 0.52] | 0.13 [0.06, 0.23] | 0.14 [0.10, 0.19] | 0.05 [0.02, 0.08] | +0.10 [+0.05, +0.15] |
| 5 | logreg | 315 | 0.42 [0.29, 0.54] | 0.14 [0.07, 0.25] | 0.15 [0.10, 0.21] | 0.05 [0.03, 0.09] | +0.10 [+0.04, +0.16] |
| 5 | random_forest | 191 | 0.23 [0.14, 0.32] | 0.07 [0.02, 0.15] | 0.12 [0.08, 0.17] | 0.04 [0.01, 0.08] | +0.08 [+0.02, +0.15] |
| 5 | hgb | 263 | 0.26 [0.16, 0.35] | 0.12 [0.05, 0.20] | 0.11 [0.06, 0.15] | 0.05 [0.02, 0.08] | +0.06 [+0.01, +0.11] |

Paired differences between methods (same bootstrap resamples); a CI that excludes 0 means the data separate the two methods.

| h (s) | A - B | F1 difference | recall@5 FA/h difference | recall@10 FA/h difference | recall@20 FA/h difference |
|---|---|---|---|---|---|
| 1 | traffic_change - logreg | +0.02 [-0.04, +0.08] | -0.06 [-0.14, +0.00] | -0.01 [-0.08, +0.10] | +0.06 [-0.05, +0.15] |
| 1 | traffic_change - random_forest | +0.02 [-0.06, +0.11] | -0.03 [-0.11, +0.05] | -0.01 [-0.15, +0.12] | +0.01 [-0.11, +0.12] |
| 1 | traffic_change - hgb | +0.04 [-0.04, +0.12] | -0.06 [-0.16, +0.05] | +0.00 [-0.13, +0.13] | +0.00 [-0.14, +0.14] |
| 1 | logreg - random_forest | +0.01 [-0.06, +0.08] | +0.03 [-0.07, +0.12] | +0.00 [-0.13, +0.10] | -0.04 [-0.16, +0.08] |
| 1 | logreg - hgb | +0.02 [-0.05, +0.09] | +0.00 [-0.11, +0.10] | +0.01 [-0.12, +0.11] | -0.06 [-0.17, +0.08] |
| 1 | random_forest - hgb | +0.01 [-0.04, +0.07] | -0.03 [-0.12, +0.07] | +0.01 [-0.10, +0.12] | -0.01 [-0.11, +0.09] |
| 3 | traffic_change - logreg | +0.03 [-0.02, +0.08] | -0.04 [-0.12, +0.04] | -0.03 [-0.08, +0.04] | +0.04 [-0.04, +0.12] |
| 3 | traffic_change - random_forest | +0.01 [-0.06, +0.07] | +0.01 [-0.06, +0.08] | +0.00 [-0.08, +0.09] | +0.07 [-0.03, +0.16] |
| 3 | traffic_change - hgb | +0.01 [-0.04, +0.07] | +0.00 [-0.09, +0.07] | +0.01 [-0.08, +0.11] | +0.06 [-0.05, +0.18] |
| 3 | logreg - random_forest | -0.02 [-0.07, +0.04] | +0.06 [-0.03, +0.14] | +0.03 [-0.06, +0.12] | +0.03 [-0.07, +0.12] |
| 3 | logreg - hgb | -0.01 [-0.07, +0.05] | +0.04 [-0.06, +0.12] | +0.04 [-0.05, +0.14] | +0.01 [-0.08, +0.13] |
| 3 | random_forest - hgb | +0.01 [-0.05, +0.06] | -0.01 [-0.08, +0.04] | +0.01 [-0.06, +0.07] | -0.01 [-0.06, +0.05] |
| 5 | traffic_change - logreg | -0.01 [-0.06, +0.04] | -0.04 [-0.09, +0.02] | -0.04 [-0.11, +0.02] | +0.00 [-0.08, +0.06] |
| 5 | traffic_change - random_forest | +0.02 [-0.03, +0.07] | -0.03 [-0.06, +0.04] | -0.03 [-0.10, +0.05] | +0.00 [-0.09, +0.06] |
| 5 | traffic_change - hgb | +0.03 [-0.01, +0.08] | -0.03 [-0.07, +0.04] | -0.01 [-0.09, +0.05] | +0.00 [-0.11, +0.09] |
| 5 | logreg - random_forest | +0.03 [-0.02, +0.08] | +0.01 [-0.04, +0.09] | +0.01 [-0.07, +0.10] | +0.00 [-0.09, +0.08] |
| 5 | logreg - hgb | +0.04 [-0.00, +0.09] | +0.01 [-0.05, +0.09] | +0.03 [-0.06, +0.11] | +0.00 [-0.10, +0.10] |
| 5 | random_forest - hgb | +0.01 [-0.03, +0.06] | +0.00 [-0.07, +0.06] | +0.01 [-0.08, +0.09] | +0.00 [-0.07, +0.09] |

Recall at a fixed false-alarm rate, read off the pooled out-of-fold score curve (threshold-free; not a deployable operating point).

| h (s) | method | recall @ 5 FA/h | recall @ 10 FA/h | recall @ 20 FA/h |
|---|---|---|---|---|
| 1 | random | 0.01 [0.00, 0.06] | 0.04 [0.00, 0.10] | 0.06 [0.01, 0.12] |
| 1 | traffic_change | 0.04 [0.00, 0.12] (vs random +0.03 [-0.04, +0.11]) | 0.12 [0.04, 0.25] (vs random +0.07 [-0.02, +0.21]) | 0.25 [0.14, 0.35] (vs random +0.19 [+0.06, +0.31]) |
| 1 | logreg | 0.10 [0.03, 0.18] (vs random +0.09 [+0.00, +0.18]) | 0.13 [0.06, 0.22] (vs random +0.09 [+0.00, +0.19]) | 0.19 [0.11, 0.29] (vs random +0.13 [+0.03, +0.25]) |
| 1 | random_forest | 0.07 [0.02, 0.14] (vs random +0.06 [-0.01, +0.13]) | 0.13 [0.05, 0.26] (vs random +0.09 [-0.01, +0.22]) | 0.23 [0.13, 0.34] (vs random +0.17 [+0.07, +0.28]) |
| 1 | hgb | 0.10 [0.03, 0.19] (vs random +0.09 [+0.00, +0.18]) | 0.12 [0.06, 0.23] (vs random +0.07 [+0.00, +0.18]) | 0.25 [0.14, 0.36] (vs random +0.19 [+0.08, +0.29]) |
| 3 | random | 0.00 [0.00, 0.03] | 0.03 [0.00, 0.08] | 0.04 [0.00, 0.10] |
| 3 | traffic_change | 0.04 [0.00, 0.12] (vs random +0.04 [+0.00, +0.12]) | 0.09 [0.03, 0.17] (vs random +0.06 [-0.02, +0.15]) | 0.16 [0.08, 0.26] (vs random +0.12 [+0.01, +0.23]) |
| 3 | logreg | 0.09 [0.02, 0.17] (vs random +0.09 [+0.01, +0.16]) | 0.12 [0.05, 0.20] (vs random +0.09 [+0.00, +0.18]) | 0.12 [0.05, 0.21] (vs random +0.07 [+0.00, +0.18]) |
| 3 | random_forest | 0.03 [0.00, 0.09] (vs random +0.03 [+0.00, +0.09]) | 0.09 [0.03, 0.15] (vs random +0.06 [-0.02, +0.14]) | 0.09 [0.04, 0.17] (vs random +0.04 [-0.03, +0.14]) |
| 3 | hgb | 0.04 [0.00, 0.12] (vs random +0.04 [+0.00, +0.12]) | 0.07 [0.02, 0.15] (vs random +0.04 [-0.02, +0.12]) | 0.10 [0.03, 0.18] (vs random +0.06 [-0.02, +0.14]) |
| 5 | random | 0.00 [0.00, 0.00] | 0.01 [0.00, 0.05] | 0.01 [0.00, 0.05] |
| 5 | traffic_change | 0.00 [0.00, 0.05] (vs random +0.00 [+0.00, +0.05]) | 0.03 [0.00, 0.08] (vs random +0.01 [-0.03, +0.07]) | 0.09 [0.01, 0.15] (vs random +0.07 [-0.00, +0.14]) |
| 5 | logreg | 0.04 [0.00, 0.10] (vs random +0.04 [+0.00, +0.10]) | 0.07 [0.02, 0.14] (vs random +0.06 [+0.00, +0.14]) | 0.09 [0.03, 0.16] (vs random +0.07 [+0.00, +0.15]) |
| 5 | random_forest | 0.03 [0.00, 0.07] (vs random +0.03 [+0.00, +0.07]) | 0.06 [0.00, 0.12] (vs random +0.04 [-0.02, +0.12]) | 0.09 [0.03, 0.16] (vs random +0.07 [+0.01, +0.15]) |
| 5 | hgb | 0.03 [0.00, 0.08] (vs random +0.03 [+0.00, +0.08]) | 0.04 [0.00, 0.11] (vs random +0.03 [-0.02, +0.10]) | 0.09 [0.02, 0.16] (vs random +0.07 [+0.00, +0.16]) |

Operating curves: `results/cv_in_lab_teams_curves.png`. Lead time at the same budget:

| method | realised FA/h | warned >= 1 s ahead | >= 3 s | >= 5 s | >= 7 s |
|---|---|---|---|---|---|
| traffic_change | 18.2 | 0.23 [0.13, 0.35] | 0.17 [0.08, 0.27] | 0.07 [0.02, 0.14] | 0.06 [0.01, 0.12] |
| logreg | 14.0 | 0.20 [0.11, 0.32] | 0.16 [0.07, 0.27] | 0.09 [0.02, 0.16] | 0.07 [0.01, 0.13] |
| random_forest | 8.9 | 0.10 [0.04, 0.18] | 0.06 [0.01, 0.12] | 0.01 [0.00, 0.05] | 0.01 [0.00, 0.05] |
| hgb | 17.8 | 0.22 [0.13, 0.32] | 0.19 [0.11, 0.29] | 0.10 [0.04, 0.19] | 0.04 [0.00, 0.10] |
| random | 7.3 | 0.03 [0.00, 0.08] | 0.03 [0.00, 0.08] | 0.01 [0.00, 0.05] | 0.01 [0.00, 0.05] |

### 7.3 Sensitivity to label alignment

Shift S = label at second t is the original fps at t+S (labels moved S s earlier vs the packets). Shifts 0/1/2 fixed in advance. Onset counts differ across shifts (onsets move into the 10 s startup skip or off the end of short calls), so rows are not on identical onset sets.

### meet (onsets: shift 0: 60, shift 1: 53, shift 2: 45)

| h (s) | method | F1, shift 0 | F1, shift 1 | F1, shift 2 | recall@20 FA/h, shift 0 | recall@20 FA/h, shift 1 | recall@20 FA/h, shift 2 |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | F1 0.32 [0.24, 0.40] | F1 0.18 [0.11, 0.24] | F1 0.17 [0.11, 0.23] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 1 | logreg | F1 0.35 [0.26, 0.45] | F1 0.26 [0.16, 0.34] | F1 0.23 [0.14, 0.31] | 0.28 [0.18, 0.40] | 0.28 [0.15, 0.41] | 0.27 [0.11, 0.40] |
| 1 | random_forest | F1 0.50 [0.39, 0.60] | F1 0.40 [0.28, 0.52] | F1 0.35 [0.21, 0.48] | 0.62 [0.46, 0.73] | 0.40 [0.27, 0.62] | 0.33 [0.20, 0.57] |
| 1 | hgb | F1 0.54 [0.45, 0.62] | F1 0.39 [0.27, 0.50] | F1 0.30 [0.19, 0.40] | 0.48 [0.39, 0.71] | 0.30 [0.17, 0.49] | 0.29 [0.16, 0.42] |
| 3 | traffic_change | F1 0.16 [0.11, 0.22] | F1 0.09 [0.04, 0.15] | F1 0.10 [0.06, 0.15] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 3 | logreg | F1 0.26 [0.18, 0.34] | F1 0.16 [0.10, 0.23] | F1 0.15 [0.09, 0.22] | 0.20 [0.09, 0.29] | 0.21 [0.09, 0.33] | 0.13 [0.05, 0.25] |
| 3 | random_forest | F1 0.42 [0.32, 0.53] | F1 0.36 [0.25, 0.45] | F1 0.22 [0.14, 0.31] | 0.35 [0.25, 0.54] | 0.26 [0.15, 0.45] | 0.18 [0.08, 0.31] |
| 3 | hgb | F1 0.36 [0.26, 0.46] | F1 0.31 [0.20, 0.43] | F1 0.22 [0.13, 0.31] | 0.27 [0.16, 0.41] | 0.30 [0.19, 0.45] | 0.27 [0.13, 0.40] |
| 5 | traffic_change | F1 0.13 [0.09, 0.18] | F1 0.11 [0.05, 0.16] | F1 0.10 [0.05, 0.16] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 5 | logreg | F1 0.14 [0.06, 0.22] | F1 0.10 [0.05, 0.15] | F1 0.10 [0.05, 0.16] | 0.13 [0.05, 0.22] | 0.08 [0.00, 0.15] | 0.04 [0.00, 0.10] |
| 5 | random_forest | F1 0.24 [0.16, 0.33] | F1 0.18 [0.10, 0.28] | F1 0.15 [0.06, 0.25] | 0.23 [0.14, 0.34] | 0.19 [0.09, 0.30] | 0.11 [0.04, 0.22] |
| 5 | hgb | F1 0.19 [0.12, 0.27] | F1 0.16 [0.09, 0.23] | F1 0.06 [0.00, 0.14] | 0.22 [0.11, 0.32] | 0.17 [0.06, 0.29] | 0.13 [0.04, 0.24] |

### teams (onsets: shift 0: 69, shift 1: 69, shift 2: 69)

| h (s) | method | F1, shift 0 | F1, shift 1 | F1, shift 2 | recall@20 FA/h, shift 0 | recall@20 FA/h, shift 1 | recall@20 FA/h, shift 2 |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | F1 0.25 [0.19, 0.32] | F1 0.25 [0.16, 0.34] | F1 0.19 [0.13, 0.24] | 0.25 [0.14, 0.35] | 0.22 [0.11, 0.32] | 0.20 [0.09, 0.29] |
| 1 | logreg | F1 0.24 [0.17, 0.31] | F1 0.20 [0.14, 0.26] | F1 0.18 [0.12, 0.25] | 0.19 [0.11, 0.29] | 0.20 [0.11, 0.31] | 0.14 [0.06, 0.24] |
| 1 | random_forest | F1 0.23 [0.16, 0.31] | F1 0.21 [0.14, 0.28] | F1 0.22 [0.16, 0.29] | 0.23 [0.13, 0.34] | 0.19 [0.10, 0.30] | 0.19 [0.11, 0.30] |
| 1 | hgb | F1 0.22 [0.15, 0.28] | F1 0.22 [0.16, 0.29] | F1 0.20 [0.15, 0.26] | 0.25 [0.14, 0.36] | 0.19 [0.09, 0.29] | 0.16 [0.08, 0.26] |
| 3 | traffic_change | F1 0.19 [0.13, 0.25] | F1 0.17 [0.11, 0.24] | F1 0.15 [0.10, 0.21] | 0.16 [0.08, 0.26] | 0.14 [0.06, 0.23] | 0.13 [0.04, 0.21] |
| 3 | logreg | F1 0.16 [0.11, 0.21] | F1 0.18 [0.13, 0.23] | F1 0.14 [0.10, 0.19] | 0.12 [0.05, 0.21] | 0.13 [0.05, 0.22] | 0.10 [0.03, 0.18] |
| 3 | random_forest | F1 0.18 [0.12, 0.24] | F1 0.16 [0.10, 0.23] | F1 0.14 [0.08, 0.18] | 0.09 [0.04, 0.17] | 0.10 [0.04, 0.19] | 0.12 [0.06, 0.20] |
| 3 | hgb | F1 0.18 [0.12, 0.23] | F1 0.19 [0.13, 0.25] | F1 0.16 [0.10, 0.21] | 0.10 [0.03, 0.18] | 0.14 [0.08, 0.25] | 0.14 [0.07, 0.23] |
| 5 | traffic_change | F1 0.14 [0.10, 0.19] | F1 0.12 [0.07, 0.18] | F1 0.13 [0.09, 0.18] | 0.09 [0.01, 0.15] | 0.09 [0.02, 0.15] | 0.09 [0.02, 0.15] |
| 5 | logreg | F1 0.15 [0.10, 0.21] | F1 0.15 [0.10, 0.19] | F1 0.14 [0.10, 0.19] | 0.09 [0.03, 0.16] | 0.07 [0.02, 0.14] | 0.07 [0.01, 0.13] |
| 5 | random_forest | F1 0.12 [0.08, 0.17] | F1 0.15 [0.10, 0.20] | F1 0.13 [0.08, 0.18] | 0.09 [0.03, 0.16] | 0.12 [0.05, 0.20] | 0.14 [0.07, 0.23] |
| 5 | hgb | F1 0.11 [0.06, 0.15] | F1 0.12 [0.08, 0.16] | F1 0.11 [0.06, 0.16] | 0.09 [0.02, 0.16] | 0.13 [0.05, 0.20] | 0.09 [0.04, 0.17] |

Meet's onset count falls with the shift (60, 53, 45) because shifted onsets move into the startup skip
or off the end of short calls, so the shift columns are not on identical onset sets. On Meet, h = 1
F1 drops for both tree models (random forest 0.50 -> 0.40 -> 0.35, gradient boosting 0.54 -> 0.39 ->
0.30) with overlapping intervals at neighbouring shifts, so the size of the drop is uncertain; the
direction is the same for every Meet method. Teams F1 stays within 0.18-0.25 at h = 1 for all methods
at all three shifts (the Teams onset count is 69 at every shift).

### 7.4 Label-lag diagnostic

Best lag between downlink byte rate and fps (negative: fps changes after the traffic change):

| dataset | app | calls | calls with a lag | -3 | -2 | -1 | +0 | +1 | +2 | +3 |
|---|---|---|---|---|---|---|---|---|---|---|
| in_lab | meet | 299 | 297 | 33 | 97 | 86 | 25 | 9 | 24 | 23 |
| in_lab | teams | 291 | 287 | 11 | 9 | 94 | 56 | 28 | 15 | 74 |
| in_lab | webex | 300 | 277 | 4 | 13 | 87 | 92 | 69 | 9 | 3 |

In Meet, 216 of 297 calls (73%) have their best lag at -3, -2 or -1 s, and 130 (44%) at -2 or -3 s:
the fps stat usually changes 1-3 s after the traffic does. The search is clipped at +-3 s so the end
bins pool larger lags. Teams is mixed (114 of 287 at -3 to -1, but 74 at +3, which probably reflects
a lag outside the window). Webex is out of scope.
## 8. What traffic looks like before an onset (precursor plots)

Figures: `results/precursors_meet.png` (23 event windows, 9 control windows) and
`results/precursors_teams.png` (46 and 137). Values are relative to each window's first-5-second
median.

- **Meet:** flat until about 5 s before onset, then packet rate and byte rate fall (to about 0.76 and
  0.65 of baseline in the last second) and inter-arrival time rises (about 1.3x). A one-second bump at
  -5 s is probably a few calls and is not interpreted.
- **Teams:** a gradual slide in byte rate from about 8 s before onset (to about 0.69) and packet rate
  from about 6 s (to about 0.76), against flat controls. Inter-arrival time is too heavy-tailed to rely on.
- **Caveats:** the last 1-2 s of the drop may be the degradation itself or receive-side delay (see
  the lag diagnostic); Meet's 9 control windows are too few to interpret the Meet comparison (the
  control selection only draws from calls that contain an event; not yet fixed); windows from one call are not independent.

## 9. Corrections to earlier reports

- **The earlier scoring was not one-to-one.** Earlier results (`03_baselines.py` and the first
  cross-validation runs) let one alarm credit several onsets and silently ignored duplicate alarms,
  while I had described the rule as one-to-one. That was wrong. Scoring is now strictly one-to-one and
  the degraded-episode mask waits for recovery; every number in this report was regenerated with it,
  and all earlier numbers are superseded (`CHANGELOG.md`).
- The earlier five-random-split results (`03_baselines.py`) showed Teams' traffic rule beating the
  learned models at every horizon. With pooled CV and intervals this is a **tie** on Teams, not a win.
  The explanation offered for it (Teams' gradual slide) is withdrawn.
- On Meet the traffic rule reached recall 0.77 only by firing about 62 false alarms/hour; at 20/hour it
  catches nothing. The earlier F1 comparison hid that.
- The Meet 1-second result is label-alignment sensitive (section 7.3).
- The RTP-feature lift reported in the earlier run (Meet logistic regression F1 0.54 -> 0.59 at h = 1)
  was within noise, was computed with <90% RTP coverage, and has not been reproduced under the new
  evaluation. It is not claimed.
- A first Teams cross-validation run was invalid (unbalanced folds) and was discarded and rerun.

## 10. Limitations and open items

- Small samples: 60 and 69 onsets; CIs are wide and several method differences are not resolvable.
- One dataset, in-lab, emulated impairments, three apps of which two are analysable.
- Not yet done: decoding impairment-trace ids into throughput/latency/loss parameters (needed before
  cross-app transfer tests); a fix for the precursor control windows; transfer tests; repo restructure
  and `config.yaml`; `StratifiedGroupKFold` with an inner 20% validation split (we use rotating folds).
- Open decision: onsets that begin while the previous episode is still recovering (13 of the 60 Meet
  onsets and 8 of the 69 Teams onsets) are kept as separate onsets, so they cannot be warned in the seconds just before them. Merging them into
  the preceding episode would change the onset definition and the onset counts; not done.
- The label-shift check shows the timing effect but cannot say which alignment is correct.

## 11. Reproducing

```
python -m unittest discover -s tests -v
python 05_cv_eval.py --manifest manifest.csv --app meet  --dataset in_lab --label-shift 0 --repeats 2 --boot 1000 --out results/ --cache <cache>
python 05_cv_eval.py --manifest manifest.csv --app teams --dataset in_lab --label-shift 0 --repeats 2 --boot 1000 --out results/ --cache <cache>
(repeat with --label-shift 1 and 2)
python 06_make_tables.py results
python 07_build_report.py
```

Each run writes `results/cv_<tag>_meta.json` (arguments, seeds, constants, library versions, git
commit or `no-commit`). Seeds: folds and random scores `2000 + repeat`, bootstrap `12345`.
