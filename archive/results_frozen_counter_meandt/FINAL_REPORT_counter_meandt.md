# Early warning of video-call quality degradation from encrypted traffic: results on the vcaml in-lab data

Status: 2026-10-16, corrected pipeline. Tables are generated from the saved result files by
`07_build_report.py` (no table is typed by hand); prose numbers were checked against those tables.
Two corrections have each changed every number (section 10). The second, made today, fixed the packet
direction and the label timing. All results from before it are frozen in `results_frozen_combined/`
(report `FINAL_REPORT_combined.md`).

## 1. Summary

**Question.** Can a passive observer who sees only packet sizes and timing warn 1, 3 or 5 seconds
before the received frame rate drops sharply? Onset = fps <= 0.6 x baseline for >= 2 consecutive
seconds (baseline = median of the previous 10 non-degraded seconds; first 10 s skipped; baselines
under 10 fps excluded). A warning at second s counts for an onset at t if h <= t - s <= 10. Matching is
one-to-one; false alarms are counted per monitored hour.

**Primary setting:** downlink-only features, frame rate from the `framesDecoded` counter, and labels at
the calibrated alignment (shift 1 s, section 6). Data: vcaml in-lab, 299 Meet calls (74 onsets), 291
Teams calls (136 onsets) and 299 Webex calls (44 onsets). Results are pooled out-of-fold predictions
with 95% CIs from a call-level bootstrap.

- **Meet: a real but modest signal.** At h = 1, random forest reaches event-F1 0.43 [0.33, 0.52] at
  22.6 false alarms/hour and gradient boosting 0.41 [0.33, 0.49] at 27.0. Random scores fired at the
  same alarm count get 0.08-0.10. At a fixed 20 false alarms/hour (read off the pooled score curve),
  random forest recalls 0.49 [0.27, 0.61] of onsets. Both tree models beat logistic regression (F1
  0.29) and the traffic rule (0.15), with paired CIs that exclude 0; the two tree models are not
  separable. At the 20/hour validation budget (realised 13.5-17.3/hour) they warn 41-45% of onsets at
  least 1 s ahead and 15-18% at least 5 s ahead.
- **Teams: weak.** h = 1 F1 is 0.25-0.31 for all four methods, but only at 60-90 false alarms/hour.
  Recall at 20 false alarms/hour is 0.12-0.15. The learned models are above rate-matched random
  (+0.14 to +0.19 F1) but not separable from each other.
- **Webex (newly analysable): small but real.** Logistic regression reaches F1 0.34 [0.22, 0.44] and
  random forest 0.28 [0.19, 0.37], both at 11.4 false alarms/hour. Recall at 20 false alarms/hour is
  0.39 for both, and it holds up at longer horizons better than Meet's (random forest 0.34 at h = 3).
  There are only 44 onsets, so the CIs are wide.
- **Direction matters.** Uplink-only features are much worse for Meet (random forest F1 0.21 vs 0.43)
  and Webex (0.14 vs 0.28) and somewhat worse for Teams (0.26 vs 0.31). Adding uplink counts and ratios
  to downlink ("both") changes h = 1 F1 by at most 0.06 in either direction.
- **Alignment matters, mostly for Meet.** Moving labels from the calibrated 1 s to 0 s raises Meet h = 1
  random forest F1 to 0.54, and moving them to 2 s lowers it to 0.32. Any headline that does not fix the
  alignment can be off by about +-0.1.
- **Longer horizons are much harder** for Meet and Teams (Meet random forest F1 0.43 / 0.28 / 0.17 at
  h = 1 / 3 / 5).
- **Earlier numbers are superseded.** The previous report's Meet F1 0.50-0.54 used mixed-direction
  features, labels whose missing seconds (mostly freezes) had been dropped, and no alignment
  calibration (section 10).
- The real-world data cannot be used with this onset definition (clips <= 29 s, not contiguous; section 4).

## 2. Data and setup

- Data: vcaml in-lab (893 calls: Meet 300, Teams 293, Webex 300) and real-world (3661 calls), 4554
  calls in `manifest.csv`; 118 packet captures have no label file. The corrected pipeline builds 889 of
  the 893 in-lab calls (3 have no inbound video stat, 1 a too-short frame counter).
- Data and caches live outside the repo (`Downloads\vcaml_data`; caches `Downloads\vcaml_cache_down`,
  `_up`, `_both`, and the original `vcaml_cache`); pass `--cache` on every script.
- Code changes are logged in `CHANGELOG.md`.

## 3. Audit

### 3.1 Onsets under the corrected labels

| app | labels | label shift (s) | calls | hours | onsets | calls with an onset | onsets/h |
|---|---|---|---|---|---|---|---|
| meet | framesPerSecond series (original) | 0 | 299 | 3.05 | 60 | 46 | 19.6 |
| meet | framesDecoded counter (corrected) | 0 | 299 | 3.16 | 79 | 68 | 25.0 |
| meet | framesDecoded counter (corrected) | 1 | 299 | 3.16 | 74 | 63 | 23.4 |
| teams | framesPerSecond series (original) | 0 | 291 | 4.12 | 69 | 52 | 16.7 |
| teams | framesDecoded counter (corrected) | 0 | 291 | 4.42 | 138 | 87 | 31.2 |
| teams | framesDecoded counter (corrected) | 1 | 291 | 4.42 | 136 | 87 | 30.8 |
| webex | framesPerSecond series (original) | 0 | 300 | 3.83 | 2 | 2 | 0.5 |
| webex | framesDecoded counter (corrected) | 0 | 299 | 4.06 | 47 | 38 | 11.6 |
| webex | framesDecoded counter (corrected) | 1 | 299 | 4.06 | 44 | 38 | 10.8 |

The original labels lost seconds (section 6) and with them most freezes. The corrected counter-based
labels give 74 Meet, 136 Teams and 44 Webex onsets at the calibrated shift. That puts Webex (38 calls
with an onset) over the >= 20 calls-with-an-onset bar for analysis, so it is now included.

### 3.2 Original audit (original labels, mixed directions; kept for reference)

| dataset | app | calls listed | calls loaded | hours | RTP ok (>=90% of packets) | events | calls with event |
|---|---|---|---|---|---|---|---|
| in_lab | meet | 300 | 299 | 3.05 | 0% | 60 | 46 |
| in_lab | teams | 293 | 291 | 4.12 | 23% | 69 | 52 |
| in_lab | webex | 300 | 300 | 3.83 | 0% | 2 | 2 |
| real_world | meet | 550 | 540 | 2.52 | 0% | 1 | 1 |
| real_world | teams | 604 | 399 | 2.09 | 0% | 0 | 0 |
| real_world | webex | 2507 | 1987 | 9.58 | 0% | 3 | 3 |

RTP fields are usable (>= 90% of UDP packets) in almost no call. The RTP-versus-IP/UDP comparison was
not rerun.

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
original labels; the conclusion does not depend on the label fix.)

## 5. Event-definition sweep (original labels; not rerun)

Events per hour under variants of the definition, pooling in-lab and real-world calls per app, computed
with the original labels:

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

Under the corrected labels Webex is no longer near zero (section 3.1); the sweep was not rerun.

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
| meet | bytes/s vs label bitrate | 0.22 (0.68) | 0.06 (0.37) | 0.22 (0.68) | 244/299 | 167/299 |
| meet | packets/s vs label packet rate | 0.16 (0.60) | 0.15 (0.42) | 0.17 (0.55) | 193/299 | 142/299 |
| teams | bytes/s vs label bitrate | 0.92 (0.99) | 0.22 (0.40) | 0.92 (0.99) | 289/289 | 211/289 |
| teams | packets/s vs label packet rate | 0.86 (0.95) | 0.17 (0.34) | 0.84 (0.94) | 288/289 | 259/289 |
| webex | bytes/s vs label bitrate | 0.83 (0.98) | 0.01 (0.18) | 0.82 (0.98) | 278/280 | 245/280 |
| webex | packets/s vs label packet rate | 0.65 (0.93) | 0.09 (0.28) | 0.63 (0.83) | 265/280 | 215/280 |

There are no unresolved ties, and only 2 Teams calls have the client in fewer than 95% of packets.
Downlink is validated against the label: its packet rate tracks the label's packet rate much better
than the uplink does (best-lag medians 0.60 / 0.95 / 0.93 for Meet / Teams / Webex, against 0.42 / 0.34
/ 0.28 for uplink), and better than all traffic combined (0.55 / 0.94 / 0.83). On bytes, downlink and
combined cannot be told apart because downlink carries 94-99% of the bytes. Meet's agreement is the
weakest: lag-0 correlations are low (0.22 bytes), and in 55 of 299 Meet calls the downlink bytes do not track
the label bitrate better than the uplink bytes.

### 6.2 Labels: frame rate from the `framesDecoded` counter

Chrome omits `framesPerSecond` in some seconds: 15-18% of in-lab calls have gaps, and 5% of Meet
calls average more than 1.38 s per sample. The original pipeline placed sample k at second k, so every
missing second (typically a freeze) disappeared and later labels slid earlier. The corrected label is
fps = (difference of the cumulative `framesDecoded` counter) / sample spacing. It sits on the counter's
own full 1 Hz grid, which has the same start and length as the bitrate and packet stats. Where
`framesPerSecond` is complete, the two agree (median absolute difference 0). The onset rule itself is
unchanged.

### 6.3 Alignment calibration

Per call, `15_direction_check.py` finds the lag L that maximises corr(downlink bytes in bin k, label
bitrate at sample k+L). L > 0 means the label is L samples late.

| app | matched series | calls | median offset (s) | mode | calls at mode | within +-1 of mode | IQR | distribution {offset: calls} |
|---|---|---|---|---|---|---|---|---|
| meet | bytes | 299 | +1 | +1 | 48% | 68% | +1 to +2 | {"-5": 6, "-4": 3, "-3": 10, "-2": 2, "-1": 6, "0": 7, "1": 144, "2": 52, "3": 37, "4": 18, "5": 14} |
| meet | pkts | 299 | +1 | +1 | 39% | 64% | +1 to +3 | {"-5": 1, "-4": 6, "-3": 8, "-2": 6, "-1": 10, "0": 6, "1": 118, "2": 66, "3": 42, "4": 22, "5": 14} |
| teams | bytes | 289 | +1 | +1 | 79% | 95% | +1 to +1 | {"-5": 2, "-4": 2, "-2": 8, "-1": 3, "0": 46, "1": 227, "2": 1} |
| teams | pkts | 289 | +1 | +1 | 79% | 96% | +1 to +1 | {"-5": 1, "-4": 1, "-3": 1, "-2": 4, "-1": 3, "0": 45, "1": 227, "2": 6, "4": 1} |
| webex | bytes | 280 | +1 | +1 | 91% | 94% | +1 to +1 | {"-4": 1, "-2": 2, "-1": 9, "0": 9, "1": 254, "3": 1, "4": 1, "5": 3} |
| webex | pkts | 280 | +1 | +1 | 82% | 89% | +1 to +1 | {"-4": 2, "-3": 2, "-2": 5, "-1": 10, "0": 18, "1": 231, "2": 1, "3": 4, "4": 2, "5": 5} |

The median and mode are +1 for every app (Teams 79%, Webex 91% and Meet 48% of calls exactly at +1;
95%, 94% and 68% within +-1). +1 is the counter convention itself: the sample at k+1 counts what
arrived during bin k = [t0+k, t0+k+1). So the primary label shift is S = 1 for every app
(`results/calibration.json`), meaning the label at second t is the counter fps at t+1. Meet's spread is
wide (interquartile range +1 to +2, tail to +5), so shifts 0 and 2 are reported as sensitivity.

### 6.4 Folds, features, methods, scoring

- **Folds:** grouped 5-fold over impairment-profile ids (equal to the call within an app; each profile is
  shared by 2-3 calls across apps), balanced by onset count and call count. Test = fold k, validation =
  fold k+1, training = the other three, so every call is tested exactly once. *Deviation from the
  plan:* rotating folds instead of `StratifiedGroupKFold` with a 20% inner validation split. The greedy
  builder balances onsets per fold directly (14-16 per Meet fold), which `StratifiedGroupKFold` cannot do
  because it stratifies per-second labels, and a whole held-out fold gives each threshold a validation
  set of disjoint groups.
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
  predict "an onset occurs between h and 10 s ahead".
- **Alarms and scoring:** an alarm starts a 5 s cooldown. Alarms in the first 10 s, or while a degraded
  episode lasts (from the onset until fps is back above 0.8 x the baseline at that onset), are not scored,
  and those seconds leave the monitored hours. Matching is strictly one-to-one (each onset takes the
  earliest unused alarm in [t-10, t-h]). Unmatched and duplicate alarms count as false; a false-alarm
  rate with duplicates ignored is also reported.
- **Thresholds:** `valF1` maximises event-F1 on the validation fold (ties -> fewer false alarms). Recall at
  5/10/20 false alarms/hour is read off the pooled out-of-fold curve; it is threshold-free and not a
  deployable operating point.
- **Random baselines:** "random" fires random scores at a validation-tuned threshold. "Rate-matched
  random" fires random scores at each method's own alarm count per fold (label-free).
- **CIs:** call-level bootstrap, 1,000 resamples, identical resamples for every method, so paired
  differences are valid. Two CV repeats with different fold seeds; tables show repeat 0.

## 7. Results (downlink features)

### 7.1 Meet (primary: label shift 1 s)

299 calls, 74 onsets; commit `no-commit` (dirty); repeats 2.

Threshold = max event-F1 on the validation fold. One-to-one matching; duplicate alarms (extra alarms in the window of an already-credited onset) count as false in the main columns and are ignored in the last FA/h column.

| h (s) | method | warned | onsets | false alarms | precision | recall | F1 | FA/h | FA/h (dups ignored) | median lead (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | random | 33 | 74 | 560 | 0.06 [0.04, 0.07] | 0.45 [0.34, 0.56] | 0.10 [0.07, 0.13] | 269.8 | 267.8 | 5.00 |
| 1 | traffic_change | 30 | 74 | 298 | 0.09 [0.06, 0.12] | 0.41 [0.28, 0.53] | 0.15 [0.10, 0.20] | 143.6 | 139.2 | 5.50 |
| 1 | logreg | 32 | 74 | 113 | 0.22 [0.15, 0.29] | 0.43 [0.32, 0.55] | 0.29 [0.21, 0.37] | 54.4 | 53.5 | 4.00 |
| 1 | random_forest | 33 | 74 | 47 | 0.41 [0.31, 0.53] | 0.45 [0.33, 0.55] | 0.43 [0.33, 0.52] | 22.6 | 21.7 | 3.00 |
| 1 | hgb | 34 | 74 | 56 | 0.38 [0.29, 0.47] | 0.46 [0.36, 0.58] | 0.41 [0.33, 0.49] | 27.0 | 25.5 | 4.00 |
| 3 | random | 32 | 74 | 681 | 0.04 [0.03, 0.06] | 0.43 [0.32, 0.54] | 0.08 [0.05, 0.11] | 328.1 | 327.1 | 6.00 |
| 3 | traffic_change | 29 | 74 | 341 | 0.08 [0.05, 0.11] | 0.39 [0.28, 0.51] | 0.13 [0.09, 0.17] | 164.3 | 161.4 | 6.00 |
| 3 | logreg | 20 | 74 | 130 | 0.13 [0.08, 0.19] | 0.27 [0.16, 0.39] | 0.18 [0.11, 0.25] | 62.6 | 62.1 | 5.00 |
| 3 | random_forest | 29 | 74 | 104 | 0.22 [0.15, 0.29] | 0.39 [0.28, 0.51] | 0.28 [0.19, 0.36] | 50.1 | 49.1 | 6.00 |
| 3 | hgb | 34 | 74 | 111 | 0.23 [0.17, 0.30] | 0.46 [0.35, 0.57] | 0.31 [0.23, 0.38] | 53.5 | 53.5 | 6.00 |
| 5 | random | 26 | 74 | 622 | 0.04 [0.03, 0.05] | 0.35 [0.25, 0.46] | 0.07 [0.05, 0.10] | 299.6 | 299.6 | 6.00 |
| 5 | traffic_change | 26 | 74 | 515 | 0.05 [0.03, 0.07] | 0.35 [0.24, 0.47] | 0.08 [0.06, 0.12] | 248.1 | 248.1 | 7.50 |
| 5 | logreg | 17 | 74 | 193 | 0.08 [0.04, 0.12] | 0.23 [0.13, 0.34] | 0.12 [0.07, 0.17] | 93.0 | 93.0 | 7.00 |
| 5 | random_forest | 13 | 74 | 62 | 0.17 [0.09, 0.26] | 0.18 [0.09, 0.26] | 0.17 [0.09, 0.26] | 29.9 | 29.9 | 6.00 |
| 5 | hgb | 20 | 74 | 130 | 0.13 [0.08, 0.19] | 0.27 [0.18, 0.37] | 0.18 [0.12, 0.24] | 62.6 | 62.6 | 6.00 |

Random scores fired at each method's own alarm count (per fold, label-free), compared with that method at its validation threshold.

| h (s) | method | alarms | recall | rate-matched random recall | F1 | rate-matched random F1 | F1 difference |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | 328 | 0.41 [0.28, 0.53] | 0.26 [0.16, 0.36] | 0.15 [0.10, 0.20] | 0.09 [0.06, 0.13] | +0.05 [+0.01, +0.11] |
| 1 | logreg | 145 | 0.43 [0.32, 0.55] | 0.14 [0.06, 0.22] | 0.29 [0.21, 0.37] | 0.09 [0.04, 0.14] | +0.20 [+0.11, +0.29] |
| 1 | random_forest | 80 | 0.45 [0.33, 0.55] | 0.08 [0.03, 0.15] | 0.43 [0.33, 0.52] | 0.08 [0.03, 0.14] | +0.35 [+0.24, +0.46] |
| 1 | hgb | 90 | 0.46 [0.36, 0.58] | 0.11 [0.04, 0.18] | 0.41 [0.33, 0.49] | 0.10 [0.04, 0.16] | +0.32 [+0.21, +0.42] |
| 3 | traffic_change | 370 | 0.39 [0.28, 0.51] | 0.23 [0.14, 0.33] | 0.13 [0.09, 0.17] | 0.08 [0.05, 0.11] | +0.05 [+0.01, +0.10] |
| 3 | logreg | 150 | 0.27 [0.16, 0.39] | 0.12 [0.05, 0.20] | 0.18 [0.11, 0.25] | 0.08 [0.03, 0.13] | +0.10 [+0.00, +0.18] |
| 3 | random_forest | 133 | 0.39 [0.28, 0.51] | 0.14 [0.06, 0.22] | 0.28 [0.19, 0.36] | 0.10 [0.04, 0.15] | +0.18 [+0.10, +0.27] |
| 3 | hgb | 145 | 0.46 [0.35, 0.57] | 0.12 [0.05, 0.21] | 0.31 [0.23, 0.38] | 0.08 [0.04, 0.14] | +0.23 [+0.14, +0.31] |
| 5 | traffic_change | 541 | 0.35 [0.24, 0.47] | 0.34 [0.23, 0.44] | 0.08 [0.06, 0.12] | 0.08 [0.05, 0.11] | +0.00 [-0.02, +0.03] |
| 5 | logreg | 210 | 0.23 [0.13, 0.34] | 0.11 [0.04, 0.18] | 0.12 [0.07, 0.17] | 0.06 [0.02, 0.09] | +0.06 [+0.00, +0.12] |
| 5 | random_forest | 75 | 0.18 [0.09, 0.26] | 0.04 [0.00, 0.09] | 0.17 [0.09, 0.26] | 0.04 [0.00, 0.09] | +0.13 [+0.04, +0.23] |
| 5 | hgb | 150 | 0.27 [0.18, 0.37] | 0.05 [0.01, 0.11] | 0.18 [0.12, 0.24] | 0.04 [0.01, 0.07] | +0.14 [+0.08, +0.21] |

Paired differences between methods (same bootstrap resamples); a CI that excludes 0 means the data separate the two methods.

| h (s) | A - B | F1 difference | recall@5 FA/h difference | recall@10 FA/h difference | recall@20 FA/h difference |
|---|---|---|---|---|---|
| 1 | traffic_change - logreg | -0.14 [-0.20, -0.08] | -0.08 [-0.16, +0.00] | -0.14 [-0.23, -0.05] | -0.19 [-0.28, -0.10] |
| 1 | traffic_change - random_forest | -0.28 [-0.36, -0.20] | -0.24 [-0.39, -0.05] | -0.35 [-0.46, -0.23] | -0.49 [-0.61, -0.27] |
| 1 | traffic_change - hgb | -0.27 [-0.34, -0.19] | -0.27 [-0.38, -0.04] | -0.34 [-0.46, -0.21] | -0.36 [-0.54, -0.26] |
| 1 | logreg - random_forest | -0.14 [-0.22, -0.05] | -0.16 [-0.35, +0.04] | -0.22 [-0.34, -0.08] | -0.30 [-0.40, -0.08] |
| 1 | logreg - hgb | -0.12 [-0.20, -0.05] | -0.19 [-0.32, +0.03] | -0.20 [-0.32, -0.06] | -0.18 [-0.36, -0.08] |
| 1 | random_forest - hgb | +0.01 [-0.06, +0.09] | -0.03 [-0.21, +0.19] | +0.01 [-0.11, +0.13] | +0.12 [-0.09, +0.21] |
| 3 | traffic_change - logreg | -0.05 [-0.11, +0.01] | -0.05 [-0.13, +0.00] | -0.09 [-0.17, -0.03] | -0.14 [-0.22, -0.05] |
| 3 | traffic_change - random_forest | -0.15 [-0.22, -0.08] | -0.07 [-0.17, -0.01] | -0.14 [-0.24, -0.05] | -0.19 [-0.29, -0.10] |
| 3 | traffic_change - hgb | -0.18 [-0.24, -0.11] | -0.09 [-0.23, -0.03] | -0.16 [-0.29, -0.09] | -0.23 [-0.33, -0.13] |
| 3 | logreg - random_forest | -0.10 [-0.18, -0.02] | -0.01 [-0.12, +0.07] | -0.04 [-0.16, +0.06] | -0.05 [-0.18, +0.05] |
| 3 | logreg - hgb | -0.13 [-0.20, -0.06] | -0.04 [-0.19, +0.05] | -0.07 [-0.21, +0.02] | -0.09 [-0.21, +0.01] |
| 3 | random_forest - hgb | -0.03 [-0.10, +0.04] | -0.03 [-0.14, +0.05] | -0.03 [-0.14, +0.04] | -0.04 [-0.14, +0.05] |
| 5 | traffic_change - logreg | -0.04 [-0.08, +0.01] | -0.01 [-0.06, +0.00] | -0.03 [-0.09, +0.00] | -0.05 [-0.13, -0.02] |
| 5 | traffic_change - random_forest | -0.09 [-0.17, -0.01] | -0.07 [-0.14, -0.02] | -0.11 [-0.17, -0.04] | -0.11 [-0.18, -0.04] |
| 5 | traffic_change - hgb | -0.09 [-0.15, -0.03] | -0.05 [-0.13, -0.01] | -0.09 [-0.17, -0.03] | -0.16 [-0.25, -0.07] |
| 5 | logreg - random_forest | -0.05 [-0.13, +0.03] | -0.05 [-0.13, +0.01] | -0.08 [-0.15, +0.01] | -0.05 [-0.12, +0.04] |
| 5 | logreg - hgb | -0.06 [-0.14, +0.01] | -0.04 [-0.12, +0.03] | -0.07 [-0.14, +0.03] | -0.11 [-0.19, +0.01] |
| 5 | random_forest - hgb | -0.00 [-0.09, +0.07] | +0.01 [-0.04, +0.07] | +0.01 [-0.05, +0.08] | -0.05 [-0.13, +0.04] |

Recall at a fixed false-alarm rate, read off the pooled out-of-fold score curve (threshold-free; not a deployable operating point).

| h (s) | method | recall @ 5 FA/h | recall @ 10 FA/h | recall @ 20 FA/h |
|---|---|---|---|---|
| 1 | random | 0.00 [0.00, 0.00] | 0.01 [0.00, 0.04] | 0.04 [0.00, 0.09] |
| 1 | traffic_change | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random -0.01 [-0.04, +0.00]) | 0.00 [0.00, 0.00] (vs random -0.04 [-0.09, +0.00]) |
| 1 | logreg | 0.08 [0.00, 0.16] (vs random +0.08 [+0.00, +0.16]) | 0.14 [0.05, 0.23] (vs random +0.12 [+0.04, +0.23]) | 0.19 [0.10, 0.28] (vs random +0.15 [+0.05, +0.26]) |
| 1 | random_forest | 0.24 [0.05, 0.39] (vs random +0.24 [+0.05, +0.39]) | 0.35 [0.23, 0.46] (vs random +0.34 [+0.21, +0.46]) | 0.49 [0.27, 0.61] (vs random +0.45 [+0.22, +0.58]) |
| 1 | hgb | 0.27 [0.04, 0.38] (vs random +0.27 [+0.04, +0.38]) | 0.34 [0.21, 0.46] (vs random +0.32 [+0.19, +0.46]) | 0.36 [0.26, 0.54] (vs random +0.32 [+0.21, +0.51]) |
| 3 | random | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.03 [0.00, 0.07] |
| 3 | traffic_change | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random -0.03 [-0.07, +0.00]) |
| 3 | logreg | 0.05 [0.00, 0.13] (vs random +0.05 [+0.00, +0.13]) | 0.09 [0.03, 0.17] (vs random +0.09 [+0.03, +0.17]) | 0.14 [0.05, 0.22] (vs random +0.11 [+0.01, +0.21]) |
| 3 | random_forest | 0.07 [0.01, 0.17] (vs random +0.07 [+0.01, +0.17]) | 0.14 [0.05, 0.24] (vs random +0.14 [+0.05, +0.24]) | 0.19 [0.10, 0.29] (vs random +0.16 [+0.06, +0.29]) |
| 3 | hgb | 0.09 [0.03, 0.23] (vs random +0.09 [+0.03, +0.23]) | 0.16 [0.09, 0.29] (vs random +0.16 [+0.09, +0.29]) | 0.23 [0.13, 0.33] (vs random +0.20 [+0.10, +0.32]) |
| 5 | random | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.03 [0.00, 0.07] |
| 5 | traffic_change | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random -0.03 [-0.07, +0.00]) |
| 5 | logreg | 0.01 [0.00, 0.06] (vs random +0.01 [+0.00, +0.06]) | 0.03 [0.00, 0.09] (vs random +0.03 [+0.00, +0.09]) | 0.05 [0.02, 0.13] (vs random +0.03 [-0.02, +0.12]) |
| 5 | random_forest | 0.07 [0.02, 0.14] (vs random +0.07 [+0.02, +0.14]) | 0.11 [0.04, 0.17] (vs random +0.11 [+0.04, +0.17]) | 0.11 [0.04, 0.18] (vs random +0.08 [+0.00, +0.17]) |
| 5 | hgb | 0.05 [0.01, 0.13] (vs random +0.05 [+0.01, +0.13]) | 0.09 [0.03, 0.17] (vs random +0.09 [+0.03, +0.17]) | 0.16 [0.07, 0.25] (vs random +0.14 [+0.03, +0.24]) |

The second repeat gives h = 1 F1 0.43-0.45 (random forest) and 0.41 (gradient boosting). Operating
curves: `results/cv_in_lab_meet_shift1_curves.png`. Lead time at the 20 false-alarms/hour validation
budget (h = 1 model):

| method | realised FA/h | warned >= 1 s ahead | >= 3 s | >= 5 s | >= 7 s |
|---|---|---|---|---|---|
| traffic_change | 3.4 | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| logreg | 12.0 | 0.15 [0.07, 0.24] | 0.11 [0.04, 0.18] | 0.05 [0.01, 0.11] | 0.01 [0.00, 0.04] |
| random_forest | 13.5 | 0.41 [0.29, 0.52] | 0.23 [0.14, 0.34] | 0.15 [0.07, 0.24] | 0.08 [0.02, 0.15] |
| hgb | 17.3 | 0.45 [0.34, 0.56] | 0.34 [0.23, 0.46] | 0.18 [0.09, 0.27] | 0.09 [0.03, 0.18] |
| random | 13.5 | 0.01 [0.00, 0.05] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |

### 7.2 Teams (primary: label shift 1 s)

291 calls, 136 onsets; commit `no-commit` (dirty); repeats 2.

Threshold = max event-F1 on the validation fold. One-to-one matching; duplicate alarms (extra alarms in the window of an already-credited onset) count as false in the main columns and are ignored in the last FA/h column.

| h (s) | method | warned | onsets | false alarms | precision | recall | F1 | FA/h | FA/h (dups ignored) | median lead (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | random | 64 | 136 | 727 | 0.08 [0.06, 0.10] | 0.47 [0.39, 0.56] | 0.14 [0.11, 0.17] | 224.6 | 222.7 | 5.00 |
| 1 | traffic_change | 60 | 136 | 292 | 0.17 [0.13, 0.21] | 0.44 [0.36, 0.53] | 0.25 [0.20, 0.29] | 90.2 | 86.2 | 5.00 |
| 1 | logreg | 63 | 136 | 252 | 0.20 [0.15, 0.25] | 0.46 [0.39, 0.54] | 0.28 [0.22, 0.33] | 77.9 | 75.4 | 4.00 |
| 1 | random_forest | 62 | 136 | 196 | 0.24 [0.19, 0.29] | 0.46 [0.37, 0.55] | 0.31 [0.26, 0.37] | 60.6 | 55.9 | 6.00 |
| 1 | hgb | 62 | 136 | 225 | 0.22 [0.17, 0.26] | 0.46 [0.36, 0.55] | 0.29 [0.24, 0.34] | 69.5 | 64.9 | 6.00 |
| 3 | random | 45 | 136 | 629 | 0.07 [0.05, 0.09] | 0.33 [0.25, 0.42] | 0.11 [0.08, 0.14] | 194.3 | 194.3 | 7.00 |
| 3 | traffic_change | 50 | 136 | 309 | 0.14 [0.11, 0.17] | 0.37 [0.30, 0.44] | 0.20 [0.16, 0.25] | 95.5 | 93.9 | 6.00 |
| 3 | logreg | 76 | 136 | 424 | 0.15 [0.12, 0.19] | 0.56 [0.48, 0.64] | 0.24 [0.19, 0.28] | 131.0 | 129.4 | 6.00 |
| 3 | random_forest | 63 | 136 | 315 | 0.17 [0.13, 0.20] | 0.46 [0.38, 0.55] | 0.25 [0.20, 0.29] | 97.3 | 94.8 | 6.00 |
| 3 | hgb | 55 | 136 | 281 | 0.16 [0.13, 0.20] | 0.40 [0.33, 0.49] | 0.23 [0.19, 0.28] | 86.8 | 85.0 | 8.00 |
| 5 | random | 44 | 136 | 776 | 0.05 [0.04, 0.07] | 0.32 [0.25, 0.41] | 0.09 [0.07, 0.12] | 239.7 | 239.7 | 8.00 |
| 5 | traffic_change | 60 | 136 | 451 | 0.12 [0.09, 0.15] | 0.44 [0.36, 0.53] | 0.19 [0.15, 0.22] | 139.3 | 139.3 | 7.00 |
| 5 | logreg | 65 | 136 | 446 | 0.13 [0.10, 0.16] | 0.48 [0.40, 0.55] | 0.20 [0.16, 0.24] | 137.8 | 137.8 | 7.00 |
| 5 | random_forest | 50 | 136 | 301 | 0.14 [0.11, 0.18] | 0.37 [0.29, 0.45] | 0.21 [0.16, 0.25] | 93.0 | 93.0 | 7.50 |
| 5 | hgb | 45 | 136 | 276 | 0.14 [0.10, 0.18] | 0.33 [0.25, 0.41] | 0.20 [0.15, 0.25] | 85.3 | 85.3 | 8.00 |

Random scores fired at each method's own alarm count (per fold, label-free), compared with that method at its validation threshold.

| h (s) | method | alarms | recall | rate-matched random recall | F1 | rate-matched random F1 | F1 difference |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | 352 | 0.44 [0.36, 0.53] | 0.24 [0.16, 0.32] | 0.25 [0.20, 0.29] | 0.14 [0.09, 0.18] | +0.11 [+0.05, +0.17] |
| 1 | logreg | 315 | 0.46 [0.39, 0.54] | 0.24 [0.16, 0.31] | 0.28 [0.22, 0.33] | 0.14 [0.09, 0.19] | +0.14 [+0.08, +0.20] |
| 1 | random_forest | 258 | 0.46 [0.37, 0.55] | 0.18 [0.12, 0.26] | 0.31 [0.26, 0.37] | 0.13 [0.08, 0.17] | +0.19 [+0.13, +0.25] |
| 1 | hgb | 287 | 0.46 [0.36, 0.55] | 0.18 [0.11, 0.24] | 0.29 [0.24, 0.34] | 0.11 [0.07, 0.16] | +0.18 [+0.12, +0.24] |
| 3 | traffic_change | 359 | 0.37 [0.30, 0.44] | 0.20 [0.13, 0.28] | 0.20 [0.16, 0.25] | 0.11 [0.07, 0.15] | +0.09 [+0.04, +0.14] |
| 3 | logreg | 500 | 0.56 [0.48, 0.64] | 0.27 [0.20, 0.35] | 0.24 [0.19, 0.28] | 0.12 [0.08, 0.15] | +0.12 [+0.08, +0.17] |
| 3 | random_forest | 378 | 0.46 [0.38, 0.55] | 0.19 [0.13, 0.26] | 0.25 [0.20, 0.29] | 0.10 [0.07, 0.14] | +0.14 [+0.10, +0.20] |
| 3 | hgb | 336 | 0.40 [0.33, 0.49] | 0.17 [0.11, 0.23] | 0.23 [0.19, 0.28] | 0.10 [0.06, 0.13] | +0.14 [+0.09, +0.18] |
| 5 | traffic_change | 511 | 0.44 [0.36, 0.53] | 0.19 [0.12, 0.27] | 0.19 [0.15, 0.22] | 0.08 [0.05, 0.11] | +0.11 [+0.06, +0.15] |
| 5 | logreg | 511 | 0.48 [0.40, 0.55] | 0.21 [0.14, 0.28] | 0.20 [0.16, 0.24] | 0.09 [0.06, 0.12] | +0.11 [+0.08, +0.15] |
| 5 | random_forest | 351 | 0.37 [0.29, 0.45] | 0.14 [0.09, 0.20] | 0.21 [0.16, 0.25] | 0.08 [0.05, 0.11] | +0.13 [+0.08, +0.18] |
| 5 | hgb | 321 | 0.33 [0.25, 0.41] | 0.14 [0.08, 0.20] | 0.20 [0.15, 0.25] | 0.08 [0.05, 0.12] | +0.11 [+0.05, +0.17] |

Paired differences between methods (same bootstrap resamples); a CI that excludes 0 means the data separate the two methods.

| h (s) | A - B | F1 difference | recall@5 FA/h difference | recall@10 FA/h difference | recall@20 FA/h difference |
|---|---|---|---|---|---|
| 1 | traffic_change - logreg | -0.03 [-0.08, +0.02] | +0.00 [-0.06, +0.02] | -0.01 [-0.08, +0.03] | -0.01 [-0.10, +0.05] |
| 1 | traffic_change - random_forest | -0.07 [-0.13, -0.01] | -0.05 [-0.12, +0.00] | -0.07 [-0.16, -0.01] | -0.02 [-0.13, +0.05] |
| 1 | traffic_change - hgb | -0.05 [-0.10, +0.01] | -0.04 [-0.10, +0.01] | -0.05 [-0.13, +0.01] | -0.04 [-0.13, +0.04] |
| 1 | logreg - random_forest | -0.04 [-0.11, +0.03] | -0.05 [-0.10, +0.02] | -0.06 [-0.14, +0.02] | -0.01 [-0.12, +0.07] |
| 1 | logreg - hgb | -0.01 [-0.08, +0.06] | -0.04 [-0.09, +0.03] | -0.04 [-0.11, +0.04] | -0.03 [-0.11, +0.06] |
| 1 | random_forest - hgb | +0.02 [-0.02, +0.06] | +0.01 [-0.04, +0.05] | +0.02 [-0.02, +0.07] | -0.01 [-0.06, +0.06] |
| 3 | traffic_change - logreg | -0.04 [-0.09, +0.01] | +0.00 [-0.04, +0.03] | +0.01 [-0.04, +0.05] | +0.00 [-0.07, +0.06] |
| 3 | traffic_change - random_forest | -0.04 [-0.10, +0.02] | +0.01 [-0.04, +0.04] | -0.04 [-0.11, +0.03] | -0.01 [-0.12, +0.05] |
| 3 | traffic_change - hgb | -0.03 [-0.08, +0.02] | -0.06 [-0.12, +0.02] | -0.07 [-0.15, -0.02] | -0.06 [-0.14, +0.01] |
| 3 | logreg - random_forest | -0.01 [-0.05, +0.04] | +0.01 [-0.03, +0.04] | -0.04 [-0.11, +0.02] | -0.01 [-0.13, +0.04] |
| 3 | logreg - hgb | +0.01 [-0.05, +0.06] | -0.06 [-0.13, +0.02] | -0.07 [-0.15, -0.02] | -0.06 [-0.14, +0.02] |
| 3 | random_forest - hgb | +0.01 [-0.02, +0.05] | -0.07 [-0.13, +0.00] | -0.03 [-0.11, +0.02] | -0.04 [-0.09, +0.04] |
| 5 | traffic_change - logreg | -0.02 [-0.05, +0.02] | +0.01 [-0.03, +0.04] | +0.00 [-0.04, +0.04] | +0.00 [-0.06, +0.04] |
| 5 | traffic_change - random_forest | -0.02 [-0.06, +0.02] | +0.01 [-0.05, +0.04] | -0.01 [-0.06, +0.03] | -0.01 [-0.09, +0.04] |
| 5 | traffic_change - hgb | -0.01 [-0.06, +0.03] | +0.00 [-0.04, +0.03] | -0.01 [-0.07, +0.02] | -0.04 [-0.11, +0.01] |
| 5 | logreg - random_forest | -0.00 [-0.05, +0.04] | +0.01 [-0.04, +0.03] | -0.01 [-0.06, +0.02] | -0.01 [-0.07, +0.04] |
| 5 | logreg - hgb | +0.00 [-0.05, +0.05] | -0.01 [-0.05, +0.02] | -0.01 [-0.07, +0.02] | -0.04 [-0.11, +0.02] |
| 5 | random_forest - hgb | +0.01 [-0.03, +0.05] | -0.01 [-0.04, +0.03] | +0.01 [-0.05, +0.04] | -0.03 [-0.08, +0.01] |

Recall at a fixed false-alarm rate, read off the pooled out-of-fold score curve (threshold-free; not a deployable operating point).

| h (s) | method | recall @ 5 FA/h | recall @ 10 FA/h | recall @ 20 FA/h |
|---|---|---|---|---|
| 1 | random | 0.00 [0.00, 0.00] | 0.01 [0.00, 0.02] | 0.03 [0.00, 0.09] |
| 1 | traffic_change | 0.02 [0.00, 0.05] (vs random +0.02 [+0.00, +0.05]) | 0.04 [0.01, 0.08] (vs random +0.04 [+0.00, +0.08]) | 0.12 [0.05, 0.17] (vs random +0.09 [-0.01, +0.15]) |
| 1 | logreg | 0.02 [0.00, 0.08] (vs random +0.02 [+0.00, +0.08]) | 0.06 [0.02, 0.12] (vs random +0.05 [+0.01, +0.12]) | 0.12 [0.07, 0.20] (vs random +0.10 [+0.02, +0.17]) |
| 1 | random_forest | 0.07 [0.03, 0.13] (vs random +0.07 [+0.03, +0.13]) | 0.12 [0.06, 0.18] (vs random +0.11 [+0.06, +0.18]) | 0.14 [0.08, 0.22] (vs random +0.11 [+0.03, +0.20]) |
| 1 | hgb | 0.07 [0.02, 0.11] (vs random +0.07 [+0.02, +0.11]) | 0.10 [0.05, 0.16] (vs random +0.09 [+0.04, +0.15]) | 0.15 [0.10, 0.22] (vs random +0.12 [+0.05, +0.20]) |
| 3 | random | 0.00 [0.00, 0.00] | 0.01 [0.00, 0.02] | 0.02 [0.00, 0.08] |
| 3 | traffic_change | 0.02 [0.00, 0.05] (vs random +0.02 [+0.00, +0.05]) | 0.04 [0.01, 0.07] (vs random +0.03 [-0.01, +0.07]) | 0.09 [0.03, 0.13] (vs random +0.07 [-0.02, +0.12]) |
| 3 | logreg | 0.02 [0.00, 0.05] (vs random +0.02 [+0.00, +0.05]) | 0.03 [0.00, 0.07] (vs random +0.02 [-0.01, +0.07]) | 0.09 [0.04, 0.14] (vs random +0.07 [-0.01, +0.12]) |
| 3 | random_forest | 0.01 [0.00, 0.05] (vs random +0.01 [+0.00, +0.05]) | 0.07 [0.01, 0.13] (vs random +0.07 [+0.01, +0.13]) | 0.10 [0.05, 0.20] (vs random +0.08 [+0.01, +0.18]) |
| 3 | hgb | 0.08 [0.01, 0.14] (vs random +0.08 [+0.01, +0.14]) | 0.10 [0.06, 0.18] (vs random +0.10 [+0.06, +0.17]) | 0.15 [0.09, 0.21] (vs random +0.12 [+0.04, +0.18]) |
| 5 | random | 0.00 [0.00, 0.00] | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.07] |
| 5 | traffic_change | 0.02 [0.00, 0.05] (vs random +0.02 [+0.00, +0.05]) | 0.02 [0.00, 0.05] (vs random +0.01 [-0.01, +0.05]) | 0.06 [0.01, 0.10] (vs random +0.05 [-0.03, +0.09]) |
| 5 | logreg | 0.01 [0.00, 0.04] (vs random +0.01 [+0.00, +0.04]) | 0.02 [0.00, 0.05] (vs random +0.01 [-0.01, +0.05]) | 0.06 [0.02, 0.10] (vs random +0.05 [-0.02, +0.09]) |
| 5 | random_forest | 0.01 [0.00, 0.05] (vs random +0.01 [+0.00, +0.05]) | 0.04 [0.01, 0.08] (vs random +0.03 [+0.00, +0.07]) | 0.07 [0.03, 0.12] (vs random +0.07 [+0.00, +0.10]) |
| 5 | hgb | 0.02 [0.00, 0.06] (vs random +0.02 [+0.00, +0.06]) | 0.03 [0.01, 0.09] (vs random +0.02 [+0.01, +0.08]) | 0.10 [0.05, 0.15] (vs random +0.10 [+0.02, +0.14]) |

In F1, the only paired difference that excludes 0 at h = 1 is random forest over the traffic rule
(+0.07 [+0.01, +0.13]). Every method needs 60-90 false alarms/hour at its F1-optimal threshold. Lead time at the
20/hour budget:

| method | realised FA/h | warned >= 1 s ahead | >= 3 s | >= 5 s | >= 7 s |
|---|---|---|---|---|---|
| traffic_change | 14.5 | 0.07 [0.03, 0.11] | 0.04 [0.01, 0.08] | 0.03 [0.01, 0.06] | 0.02 [0.00, 0.05] |
| logreg | 10.5 | 0.05 [0.02, 0.09] | 0.03 [0.01, 0.06] | 0.01 [0.00, 0.04] | 0.01 [0.00, 0.04] |
| random_forest | 17.6 | 0.21 [0.14, 0.28] | 0.13 [0.07, 0.19] | 0.08 [0.04, 0.13] | 0.07 [0.03, 0.12] |
| hgb | 16.1 | 0.18 [0.12, 0.25] | 0.13 [0.08, 0.19] | 0.09 [0.05, 0.14] | 0.07 [0.03, 0.11] |
| random | 13.0 | 0.02 [0.00, 0.05] | 0.01 [0.00, 0.04] | 0.01 [0.00, 0.03] | 0.01 [0.00, 0.03] |

### 7.3 Webex (primary: label shift 1 s; newly analysable)

299 calls, 44 onsets; commit `no-commit` (dirty); repeats 2.

Threshold = max event-F1 on the validation fold. One-to-one matching; duplicate alarms (extra alarms in the window of an already-credited onset) count as false in the main columns and are ignored in the last FA/h column.

| h (s) | method | warned | onsets | false alarms | precision | recall | F1 | FA/h | FA/h (dups ignored) | median lead (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | random | 12 | 44 | 373 | 0.03 [0.01, 0.05] | 0.27 [0.14, 0.40] | 0.06 [0.03, 0.09] | 121.8 | 121.8 | 4.50 |
| 1 | traffic_change | 20 | 44 | 482 | 0.04 [0.02, 0.06] | 0.45 [0.31, 0.60] | 0.07 [0.04, 0.11] | 157.3 | 155.7 | 7.00 |
| 1 | logreg | 16 | 44 | 35 | 0.31 [0.22, 0.43] | 0.36 [0.21, 0.52] | 0.34 [0.22, 0.44] | 11.4 | 11.1 | 5.00 |
| 1 | random_forest | 13 | 44 | 35 | 0.27 [0.18, 0.39] | 0.30 [0.17, 0.43] | 0.28 [0.19, 0.37] | 11.4 | 11.4 | 6.00 |
| 1 | hgb | 12 | 44 | 41 | 0.23 [0.14, 0.33] | 0.27 [0.15, 0.41] | 0.25 [0.15, 0.34] | 13.4 | 12.7 | 5.50 |
| 3 | random | 14 | 44 | 661 | 0.02 [0.01, 0.04] | 0.32 [0.18, 0.46] | 0.04 [0.02, 0.06] | 215.8 | 215.5 | 6.00 |
| 3 | traffic_change | 17 | 44 | 453 | 0.04 [0.02, 0.06] | 0.39 [0.23, 0.55] | 0.07 [0.04, 0.10] | 147.9 | 146.9 | 7.00 |
| 3 | logreg | 14 | 44 | 46 | 0.23 [0.15, 0.31] | 0.32 [0.18, 0.45] | 0.27 [0.17, 0.35] | 15.0 | 14.7 | 6.00 |
| 3 | random_forest | 16 | 44 | 46 | 0.26 [0.19, 0.35] | 0.36 [0.21, 0.53] | 0.30 [0.21, 0.38] | 15.0 | 14.7 | 7.00 |
| 3 | hgb | 15 | 44 | 68 | 0.18 [0.12, 0.25] | 0.34 [0.18, 0.49] | 0.24 [0.15, 0.31] | 22.2 | 21.9 | 6.00 |
| 5 | random | 16 | 44 | 764 | 0.02 [0.01, 0.03] | 0.36 [0.22, 0.52] | 0.04 [0.02, 0.06] | 249.4 | 249.4 | 9.00 |
| 5 | traffic_change | 17 | 44 | 501 | 0.03 [0.02, 0.05] | 0.39 [0.25, 0.52] | 0.06 [0.03, 0.09] | 163.5 | 163.5 | 8.00 |
| 5 | logreg | 15 | 44 | 80 | 0.16 [0.10, 0.22] | 0.34 [0.20, 0.49] | 0.22 [0.13, 0.29] | 26.1 | 26.1 | 6.00 |
| 5 | random_forest | 12 | 44 | 60 | 0.17 [0.10, 0.25] | 0.27 [0.14, 0.42] | 0.21 [0.12, 0.29] | 19.6 | 19.6 | 7.00 |
| 5 | hgb | 11 | 44 | 53 | 0.17 [0.10, 0.25] | 0.25 [0.13, 0.40] | 0.20 [0.12, 0.29] | 17.3 | 17.3 | 7.00 |

Random scores fired at each method's own alarm count (per fold, label-free), compared with that method at its validation threshold.

| h (s) | method | alarms | recall | rate-matched random recall | F1 | rate-matched random F1 | F1 difference |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | 502 | 0.45 [0.31, 0.60] | 0.39 [0.25, 0.53] | 0.07 [0.04, 0.11] | 0.06 [0.03, 0.09] | +0.01 [-0.02, +0.04] |
| 1 | logreg | 51 | 0.36 [0.21, 0.52] | 0.07 [0.00, 0.15] | 0.34 [0.22, 0.44] | 0.06 [0.00, 0.13] | +0.27 [+0.17, +0.37] |
| 1 | random_forest | 48 | 0.30 [0.17, 0.43] | 0.02 [0.00, 0.08] | 0.28 [0.19, 0.37] | 0.02 [0.00, 0.07] | +0.26 [+0.15, +0.36] |
| 1 | hgb | 53 | 0.27 [0.15, 0.41] | 0.02 [0.00, 0.08] | 0.25 [0.15, 0.34] | 0.02 [0.00, 0.07] | +0.23 [+0.11, +0.33] |
| 3 | traffic_change | 470 | 0.39 [0.23, 0.55] | 0.30 [0.17, 0.44] | 0.07 [0.04, 0.10] | 0.05 [0.03, 0.08] | +0.02 [-0.01, +0.05] |
| 3 | logreg | 60 | 0.32 [0.18, 0.45] | 0.05 [0.00, 0.12] | 0.27 [0.17, 0.35] | 0.04 [0.00, 0.09] | +0.23 [+0.13, +0.32] |
| 3 | random_forest | 62 | 0.36 [0.21, 0.53] | 0.05 [0.00, 0.12] | 0.30 [0.21, 0.38] | 0.04 [0.00, 0.09] | +0.26 [+0.16, +0.35] |
| 3 | hgb | 83 | 0.34 [0.18, 0.49] | 0.05 [0.00, 0.12] | 0.24 [0.15, 0.31] | 0.03 [0.00, 0.08] | +0.20 [+0.12, +0.29] |
| 5 | traffic_change | 518 | 0.39 [0.25, 0.52] | 0.25 [0.13, 0.39] | 0.06 [0.03, 0.09] | 0.04 [0.02, 0.06] | +0.02 [-0.00, +0.04] |
| 5 | logreg | 95 | 0.34 [0.20, 0.49] | 0.07 [0.00, 0.15] | 0.22 [0.13, 0.29] | 0.04 [0.00, 0.09] | +0.17 [+0.09, +0.25] |
| 5 | random_forest | 72 | 0.27 [0.14, 0.42] | 0.02 [0.00, 0.08] | 0.21 [0.12, 0.29] | 0.02 [0.00, 0.06] | +0.19 [+0.09, +0.28] |
| 5 | hgb | 64 | 0.25 [0.13, 0.40] | 0.02 [0.00, 0.08] | 0.20 [0.12, 0.29] | 0.02 [0.00, 0.06] | +0.19 [+0.08, +0.28] |

Paired differences between methods (same bootstrap resamples); a CI that excludes 0 means the data separate the two methods.

| h (s) | A - B | F1 difference | recall@5 FA/h difference | recall@10 FA/h difference | recall@20 FA/h difference |
|---|---|---|---|---|---|
| 1 | traffic_change - logreg | -0.26 [-0.36, -0.15] | -0.11 [-0.26, +0.00] | -0.27 [-0.40, -0.14] | -0.39 [-0.51, -0.22] |
| 1 | traffic_change - random_forest | -0.21 [-0.30, -0.13] | -0.11 [-0.25, +0.00] | -0.25 [-0.37, -0.13] | -0.39 [-0.55, -0.24] |
| 1 | traffic_change - hgb | -0.17 [-0.26, -0.09] | -0.20 [-0.33, -0.10] | -0.25 [-0.38, -0.13] | -0.25 [-0.48, -0.16] |
| 1 | logreg - random_forest | +0.05 [-0.04, +0.14] | +0.00 [-0.15, +0.15] | +0.02 [-0.10, +0.15] | +0.00 [-0.17, +0.10] |
| 1 | logreg - hgb | +0.09 [-0.01, +0.18] | -0.09 [-0.25, +0.06] | +0.02 [-0.12, +0.15] | +0.14 [-0.11, +0.23] |
| 1 | random_forest - hgb | +0.04 [-0.02, +0.09] | -0.09 [-0.25, +0.05] | +0.00 [-0.12, +0.13] | +0.14 [-0.07, +0.24] |
| 3 | traffic_change - logreg | -0.20 [-0.28, -0.12] | -0.07 [-0.19, +0.00] | -0.25 [-0.36, -0.11] | -0.34 [-0.46, -0.19] |
| 3 | traffic_change - random_forest | -0.24 [-0.31, -0.16] | -0.07 [-0.24, -0.02] | -0.30 [-0.39, -0.09] | -0.34 [-0.50, -0.24] |
| 3 | traffic_change - hgb | -0.17 [-0.24, -0.09] | -0.07 [-0.24, -0.02] | -0.23 [-0.36, -0.12] | -0.27 [-0.47, -0.17] |
| 3 | logreg - random_forest | -0.03 [-0.14, +0.08] | +0.00 [-0.14, +0.10] | -0.05 [-0.17, +0.15] | +0.00 [-0.17, +0.07] |
| 3 | logreg - hgb | +0.03 [-0.06, +0.13] | +0.00 [-0.17, +0.09] | +0.02 [-0.16, +0.15] | +0.07 [-0.15, +0.17] |
| 3 | random_forest - hgb | +0.07 [+0.00, +0.13] | +0.00 [-0.15, +0.09] | +0.07 [-0.14, +0.15] | +0.07 [-0.08, +0.20] |
| 5 | traffic_change - logreg | -0.16 [-0.23, -0.08] | -0.09 [-0.18, +0.00] | -0.20 [-0.30, -0.07] | -0.32 [-0.44, -0.17] |
| 5 | traffic_change - random_forest | -0.15 [-0.23, -0.07] | -0.14 [-0.23, -0.03] | -0.20 [-0.33, -0.12] | -0.27 [-0.42, -0.17] |
| 5 | traffic_change - hgb | -0.14 [-0.23, -0.06] | -0.11 [-0.24, -0.04] | -0.14 [-0.30, -0.08] | -0.23 [-0.38, -0.12] |
| 5 | logreg - random_forest | +0.01 [-0.10, +0.11] | -0.05 [-0.15, +0.08] | +0.00 [-0.20, +0.10] | +0.05 [-0.13, +0.17] |
| 5 | logreg - hgb | +0.01 [-0.09, +0.12] | -0.02 [-0.18, +0.09] | +0.07 [-0.14, +0.15] | +0.09 [-0.11, +0.23] |
| 5 | random_forest - hgb | +0.00 [-0.06, +0.06] | +0.02 [-0.13, +0.11] | +0.07 [-0.07, +0.15] | +0.05 [-0.06, +0.17] |

Recall at a fixed false-alarm rate, read off the pooled out-of-fold score curve (threshold-free; not a deployable operating point).

| h (s) | method | recall @ 5 FA/h | recall @ 10 FA/h | recall @ 20 FA/h |
|---|---|---|---|---|
| 1 | random | 0.00 [0.00, 0.00] | 0.02 [0.00, 0.07] | 0.02 [0.00, 0.12] |
| 1 | traffic_change | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random -0.02 [-0.07, +0.00]) | 0.00 [0.00, 0.00] (vs random -0.02 [-0.12, +0.00]) |
| 1 | logreg | 0.11 [0.00, 0.26] (vs random +0.11 [+0.00, +0.26]) | 0.27 [0.14, 0.40] (vs random +0.25 [+0.10, +0.39]) | 0.39 [0.22, 0.51] (vs random +0.36 [+0.18, +0.49]) |
| 1 | random_forest | 0.11 [0.00, 0.25] (vs random +0.11 [+0.00, +0.25]) | 0.25 [0.13, 0.37] (vs random +0.23 [+0.10, +0.36]) | 0.39 [0.24, 0.55] (vs random +0.36 [+0.18, +0.51]) |
| 1 | hgb | 0.20 [0.10, 0.33] (vs random +0.20 [+0.10, +0.33]) | 0.25 [0.13, 0.38] (vs random +0.23 [+0.10, +0.38]) | 0.25 [0.16, 0.48] (vs random +0.23 [+0.10, +0.46]) |
| 3 | random | 0.00 [0.00, 0.00] | 0.02 [0.00, 0.07] | 0.02 [0.00, 0.12] |
| 3 | traffic_change | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random -0.02 [-0.07, +0.00]) | 0.00 [0.00, 0.00] (vs random -0.02 [-0.12, +0.00]) |
| 3 | logreg | 0.07 [0.00, 0.19] (vs random +0.07 [+0.00, +0.19]) | 0.25 [0.11, 0.36] (vs random +0.23 [+0.08, +0.35]) | 0.34 [0.19, 0.46] (vs random +0.32 [+0.15, +0.44]) |
| 3 | random_forest | 0.07 [0.02, 0.24] (vs random +0.07 [+0.02, +0.24]) | 0.30 [0.09, 0.39] (vs random +0.27 [+0.07, +0.38]) | 0.34 [0.24, 0.50] (vs random +0.32 [+0.18, +0.48]) |
| 3 | hgb | 0.07 [0.02, 0.24] (vs random +0.07 [+0.02, +0.24]) | 0.23 [0.12, 0.36] (vs random +0.20 [+0.09, +0.35]) | 0.27 [0.17, 0.47] (vs random +0.25 [+0.11, +0.44]) |
| 5 | random | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.08] |
| 5 | traffic_change | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random +0.00 [+0.00, +0.00]) | 0.00 [0.00, 0.00] (vs random +0.00 [-0.08, +0.00]) |
| 5 | logreg | 0.09 [0.00, 0.18] (vs random +0.09 [+0.00, +0.18]) | 0.20 [0.07, 0.30] (vs random +0.20 [+0.07, +0.30]) | 0.32 [0.17, 0.44] (vs random +0.32 [+0.15, +0.44]) |
| 5 | random_forest | 0.14 [0.03, 0.23] (vs random +0.14 [+0.03, +0.23]) | 0.20 [0.12, 0.33] (vs random +0.20 [+0.12, +0.33]) | 0.27 [0.17, 0.42] (vs random +0.27 [+0.14, +0.41]) |
| 5 | hgb | 0.11 [0.04, 0.24] (vs random +0.11 [+0.04, +0.24]) | 0.14 [0.08, 0.30] (vs random +0.14 [+0.08, +0.30]) | 0.23 [0.12, 0.38] (vs random +0.23 [+0.09, +0.37]) |

With 44 onsets the CIs are wide. The learned models beat the traffic rule (paired F1 differences
-0.17 to -0.26 for the rule, all excluding 0) and rate-matched random, but are not separable from each
other. The traffic rule fails completely: all 40 of its largest byte-rate drops are in calls without an
onset (section 7.7). Lead time at the 20/hour budget:

| method | realised FA/h | warned >= 1 s ahead | >= 3 s | >= 5 s | >= 7 s |
|---|---|---|---|---|---|
| traffic_change | 5.2 | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| logreg | 10.1 | 0.32 [0.16, 0.48] | 0.25 [0.12, 0.39] | 0.20 [0.08, 0.33] | 0.05 [0.00, 0.12] |
| random_forest | 18.6 | 0.39 [0.22, 0.55] | 0.32 [0.17, 0.45] | 0.25 [0.11, 0.38] | 0.11 [0.03, 0.23] |
| hgb | 9.8 | 0.27 [0.15, 0.41] | 0.25 [0.13, 0.38] | 0.14 [0.05, 0.26] | 0.11 [0.03, 0.23] |
| random | 11.1 | 0.02 [0.00, 0.08] | 0.02 [0.00, 0.08] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |

### 7.4 Feature variants: downlink vs uplink vs both

Downlink only (primary), uplink only, and both directions (downlink statistics plus uplink counts and uplink/downlink ratios), each at the calibrated label shift. Event-F1 at the validation-F1 threshold and recall at 20 false alarms/h read off the pooled out-of-fold curve, 95% CIs.

### meet (label shift 1 s)

| h (s) | method | F1 downlink | F1 uplink | F1 both | recall@20 FA/h downlink | recall@20 FA/h uplink | recall@20 FA/h both |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | 0.15 [0.10, 0.20] | 0.12 [0.08, 0.15] | 0.15 [0.10, 0.20] | 0.00 [0.00, 0.00] | 0.01 [0.00, 0.05] | 0.00 [0.00, 0.00] |
| 1 | logreg | 0.29 [0.21, 0.37] | 0.21 [0.15, 0.28] | 0.30 [0.22, 0.37] | 0.19 [0.10, 0.28] | 0.11 [0.04, 0.18] | 0.19 [0.11, 0.29] |
| 1 | random_forest | 0.43 [0.33, 0.52] | 0.21 [0.13, 0.29] | 0.43 [0.33, 0.52] | 0.49 [0.27, 0.61] | 0.18 [0.10, 0.29] | 0.47 [0.29, 0.59] |
| 1 | hgb | 0.41 [0.33, 0.49] | 0.19 [0.13, 0.26] | 0.45 [0.35, 0.54] | 0.36 [0.26, 0.54] | 0.16 [0.07, 0.25] | 0.36 [0.27, 0.53] |
| 3 | traffic_change | 0.13 [0.09, 0.17] | 0.10 [0.07, 0.13] | 0.13 [0.09, 0.17] | 0.00 [0.00, 0.00] | 0.01 [0.00, 0.05] | 0.00 [0.00, 0.00] |
| 3 | logreg | 0.18 [0.11, 0.25] | 0.16 [0.10, 0.22] | 0.19 [0.14, 0.25] | 0.14 [0.05, 0.22] | 0.08 [0.02, 0.14] | 0.15 [0.06, 0.23] |
| 3 | random_forest | 0.28 [0.19, 0.36] | 0.16 [0.11, 0.22] | 0.29 [0.20, 0.37] | 0.19 [0.10, 0.29] | 0.12 [0.05, 0.20] | 0.18 [0.09, 0.26] |
| 3 | hgb | 0.31 [0.23, 0.38] | 0.15 [0.10, 0.20] | 0.28 [0.18, 0.37] | 0.23 [0.13, 0.33] | 0.01 [0.00, 0.07] | 0.23 [0.12, 0.33] |
| 5 | traffic_change | 0.08 [0.06, 0.12] | 0.08 [0.06, 0.11] | 0.08 [0.06, 0.12] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 5 | logreg | 0.12 [0.07, 0.17] | 0.10 [0.06, 0.13] | 0.13 [0.08, 0.19] | 0.05 [0.02, 0.13] | 0.05 [0.00, 0.11] | 0.05 [0.01, 0.12] |
| 5 | random_forest | 0.17 [0.09, 0.26] | 0.10 [0.07, 0.13] | 0.20 [0.11, 0.28] | 0.11 [0.04, 0.18] | 0.05 [0.01, 0.12] | 0.15 [0.07, 0.23] |
| 5 | hgb | 0.18 [0.12, 0.24] | 0.09 [0.05, 0.13] | 0.19 [0.13, 0.26] | 0.16 [0.07, 0.25] | 0.04 [0.00, 0.11] | 0.14 [0.06, 0.22] |

### teams (label shift 1 s)

| h (s) | method | F1 downlink | F1 uplink | F1 both | recall@20 FA/h downlink | recall@20 FA/h uplink | recall@20 FA/h both |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | 0.25 [0.20, 0.29] | 0.18 [0.13, 0.22] | 0.25 [0.20, 0.29] | 0.12 [0.05, 0.17] | 0.07 [0.03, 0.11] | 0.12 [0.05, 0.17] |
| 1 | logreg | 0.28 [0.22, 0.33] | 0.25 [0.19, 0.30] | 0.28 [0.22, 0.33] | 0.12 [0.07, 0.20] | 0.07 [0.03, 0.11] | 0.14 [0.08, 0.21] |
| 1 | random_forest | 0.31 [0.26, 0.37] | 0.26 [0.20, 0.31] | 0.32 [0.26, 0.38] | 0.14 [0.08, 0.22] | 0.15 [0.08, 0.22] | 0.12 [0.08, 0.28] |
| 1 | hgb | 0.29 [0.24, 0.34] | 0.24 [0.18, 0.30] | 0.32 [0.27, 0.37] | 0.15 [0.10, 0.22] | 0.12 [0.05, 0.18] | 0.18 [0.12, 0.25] |
| 3 | traffic_change | 0.20 [0.16, 0.25] | 0.14 [0.10, 0.18] | 0.20 [0.16, 0.25] | 0.09 [0.03, 0.13] | 0.06 [0.02, 0.10] | 0.09 [0.03, 0.13] |
| 3 | logreg | 0.24 [0.19, 0.28] | 0.23 [0.18, 0.28] | 0.23 [0.19, 0.27] | 0.09 [0.04, 0.14] | 0.05 [0.02, 0.09] | 0.09 [0.04, 0.13] |
| 3 | random_forest | 0.25 [0.20, 0.29] | 0.21 [0.16, 0.25] | 0.24 [0.19, 0.28] | 0.10 [0.05, 0.20] | 0.08 [0.04, 0.13] | 0.10 [0.05, 0.18] |
| 3 | hgb | 0.23 [0.19, 0.28] | 0.20 [0.15, 0.24] | 0.23 [0.18, 0.28] | 0.15 [0.09, 0.21] | 0.10 [0.05, 0.16] | 0.10 [0.05, 0.18] |
| 5 | traffic_change | 0.19 [0.15, 0.22] | 0.13 [0.09, 0.16] | 0.19 [0.15, 0.22] | 0.06 [0.01, 0.10] | 0.04 [0.01, 0.07] | 0.06 [0.01, 0.10] |
| 5 | logreg | 0.20 [0.16, 0.24] | 0.20 [0.15, 0.24] | 0.19 [0.15, 0.23] | 0.06 [0.02, 0.10] | 0.04 [0.01, 0.08] | 0.03 [0.01, 0.10] |
| 5 | random_forest | 0.21 [0.16, 0.25] | 0.18 [0.12, 0.22] | 0.24 [0.19, 0.29] | 0.07 [0.03, 0.12] | 0.08 [0.03, 0.14] | 0.10 [0.05, 0.16] |
| 5 | hgb | 0.20 [0.15, 0.25] | 0.16 [0.12, 0.21] | 0.17 [0.13, 0.22] | 0.10 [0.05, 0.15] | 0.06 [0.02, 0.10] | 0.11 [0.06, 0.16] |

### webex (label shift 1 s)

| h (s) | method | F1 downlink | F1 uplink | F1 both | recall@20 FA/h downlink | recall@20 FA/h uplink | recall@20 FA/h both |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | 0.07 [0.04, 0.11] | 0.05 [0.03, 0.07] | 0.07 [0.04, 0.11] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 1 | logreg | 0.34 [0.22, 0.44] | 0.06 [0.03, 0.10] | 0.28 [0.17, 0.37] | 0.39 [0.22, 0.51] | 0.05 [0.00, 0.11] | 0.34 [0.19, 0.49] |
| 1 | random_forest | 0.28 [0.19, 0.37] | 0.14 [0.09, 0.19] | 0.29 [0.21, 0.38] | 0.39 [0.24, 0.55] | 0.11 [0.04, 0.22] | 0.34 [0.22, 0.52] |
| 1 | hgb | 0.25 [0.15, 0.34] | 0.10 [0.05, 0.16] | 0.31 [0.20, 0.41] | 0.25 [0.16, 0.48] | 0.16 [0.06, 0.26] | 0.25 [0.16, 0.54] |
| 3 | traffic_change | 0.07 [0.04, 0.10] | 0.04 [0.02, 0.06] | 0.07 [0.04, 0.10] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 3 | logreg | 0.27 [0.17, 0.35] | 0.03 [0.02, 0.06] | 0.27 [0.16, 0.36] | 0.34 [0.19, 0.46] | 0.00 [0.00, 0.00] | 0.34 [0.19, 0.46] |
| 3 | random_forest | 0.30 [0.21, 0.38] | 0.11 [0.06, 0.15] | 0.32 [0.22, 0.41] | 0.34 [0.24, 0.50] | 0.11 [0.04, 0.23] | 0.34 [0.22, 0.50] |
| 3 | hgb | 0.24 [0.15, 0.31] | 0.07 [0.04, 0.11] | 0.26 [0.17, 0.35] | 0.27 [0.17, 0.47] | 0.11 [0.04, 0.23] | 0.34 [0.20, 0.50] |
| 5 | traffic_change | 0.06 [0.03, 0.09] | 0.04 [0.02, 0.06] | 0.06 [0.03, 0.09] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 5 | logreg | 0.22 [0.13, 0.29] | 0.03 [0.01, 0.04] | 0.25 [0.16, 0.32] | 0.32 [0.17, 0.44] | 0.00 [0.00, 0.00] | 0.30 [0.17, 0.43] |
| 5 | random_forest | 0.21 [0.12, 0.29] | 0.11 [0.05, 0.16] | 0.14 [0.06, 0.23] | 0.27 [0.17, 0.42] | 0.07 [0.00, 0.16] | 0.32 [0.19, 0.46] |
| 5 | hgb | 0.20 [0.12, 0.29] | 0.08 [0.05, 0.12] | 0.14 [0.08, 0.20] | 0.23 [0.12, 0.38] | 0.07 [0.00, 0.17] | 0.20 [0.10, 0.36] |

- **Downlink beats uplink** wherever there is a signal. At h = 1, Meet random forest gets 0.43 with
  downlink and 0.21 with uplink; Webex logistic regression 0.34 and 0.06. Teams uplink retains more
  (random forest 0.26 vs 0.31).
- **Both directions add nothing reliable.** h = 1 F1 with "both" is within -0.06 to +0.06 of downlink
  for every method and app, with overlapping CIs.

### 7.5 Sensitivity to label alignment (downlink)

Shift S = label at second t is the original fps at t+S (labels moved S s earlier vs the packets). Shifts 0/1/2 fixed in advance; the calibrated shift (primary) is marked. Onset counts differ across shifts (onsets move into the 10 s startup skip or off the end of short calls), so rows are not on identical onset sets.

### meet (onsets: shift 0: 79, shift 1: 74, shift 2: 69)

| h (s) | method | F1, shift 0 | F1, shift 1 (primary) | F1, shift 2 | recall@20 FA/h, shift 0 | recall@20 FA/h, shift 1 (primary) | recall@20 FA/h, shift 2 |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | F1 0.32 [0.24, 0.39] | F1 0.15 [0.10, 0.20] | F1 0.16 [0.11, 0.21] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 1 | logreg | F1 0.40 [0.31, 0.48] | F1 0.29 [0.21, 0.37] | F1 0.21 [0.12, 0.29] | 0.25 [0.17, 0.47] | 0.19 [0.10, 0.28] | 0.16 [0.07, 0.25] |
| 1 | random_forest | F1 0.54 [0.45, 0.62] | F1 0.43 [0.33, 0.52] | F1 0.32 [0.23, 0.40] | 0.51 [0.39, 0.62] | 0.49 [0.27, 0.61] | 0.22 [0.13, 0.48] |
| 1 | hgb | F1 0.51 [0.40, 0.60] | F1 0.41 [0.33, 0.49] | F1 0.32 [0.24, 0.41] | 0.41 [0.32, 0.59] | 0.36 [0.26, 0.54] | 0.23 [0.13, 0.33] |
| 3 | traffic_change | F1 0.17 [0.11, 0.23] | F1 0.13 [0.09, 0.17] | F1 0.11 [0.07, 0.16] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 3 | logreg | F1 0.30 [0.21, 0.38] | F1 0.18 [0.11, 0.25] | F1 0.18 [0.11, 0.25] | 0.19 [0.10, 0.28] | 0.14 [0.05, 0.22] | 0.09 [0.03, 0.16] |
| 3 | random_forest | F1 0.30 [0.21, 0.38] | F1 0.28 [0.19, 0.36] | F1 0.23 [0.16, 0.31] | 0.25 [0.16, 0.36] | 0.19 [0.10, 0.29] | 0.14 [0.06, 0.24] |
| 3 | hgb | F1 0.26 [0.18, 0.33] | F1 0.31 [0.23, 0.38] | F1 0.19 [0.13, 0.25] | 0.25 [0.16, 0.36] | 0.23 [0.13, 0.33] | 0.14 [0.07, 0.25] |
| 5 | traffic_change | F1 0.12 [0.08, 0.17] | F1 0.08 [0.06, 0.12] | F1 0.09 [0.06, 0.13] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 5 | logreg | F1 0.13 [0.07, 0.19] | F1 0.12 [0.07, 0.17] | F1 0.13 [0.09, 0.18] | 0.09 [0.02, 0.15] | 0.05 [0.02, 0.13] | 0.06 [0.00, 0.12] |
| 5 | random_forest | F1 0.21 [0.14, 0.27] | F1 0.17 [0.09, 0.26] | F1 0.15 [0.08, 0.22] | 0.18 [0.09, 0.26] | 0.11 [0.04, 0.18] | 0.17 [0.08, 0.27] |
| 5 | hgb | F1 0.16 [0.11, 0.22] | F1 0.18 [0.12, 0.24] | F1 0.16 [0.11, 0.22] | 0.13 [0.04, 0.21] | 0.16 [0.07, 0.25] | 0.14 [0.07, 0.23] |

### teams (onsets: shift 0: 138, shift 1: 136, shift 2: 133)

| h (s) | method | F1, shift 0 | F1, shift 1 (primary) | F1, shift 2 | recall@20 FA/h, shift 0 | recall@20 FA/h, shift 1 (primary) | recall@20 FA/h, shift 2 |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | F1 0.30 [0.24, 0.36] | F1 0.25 [0.20, 0.29] | F1 0.24 [0.19, 0.29] | 0.25 [0.18, 0.32] | 0.12 [0.05, 0.17] | 0.10 [0.04, 0.15] |
| 1 | logreg | F1 0.35 [0.28, 0.41] | F1 0.28 [0.22, 0.33] | F1 0.22 [0.17, 0.28] | 0.22 [0.15, 0.31] | 0.12 [0.07, 0.20] | 0.10 [0.05, 0.16] |
| 1 | random_forest | F1 0.38 [0.31, 0.44] | F1 0.31 [0.26, 0.37] | F1 0.30 [0.24, 0.36] | 0.22 [0.16, 0.34] | 0.14 [0.08, 0.22] | 0.14 [0.09, 0.29] |
| 1 | hgb | F1 0.30 [0.24, 0.37] | F1 0.29 [0.24, 0.34] | F1 0.28 [0.22, 0.33] | 0.21 [0.15, 0.27] | 0.15 [0.10, 0.22] | 0.16 [0.10, 0.26] |
| 3 | traffic_change | F1 0.23 [0.18, 0.28] | F1 0.20 [0.16, 0.25] | F1 0.24 [0.19, 0.29] | 0.09 [0.04, 0.15] | 0.09 [0.03, 0.13] | 0.07 [0.02, 0.12] |
| 3 | logreg | F1 0.26 [0.21, 0.32] | F1 0.24 [0.19, 0.28] | F1 0.21 [0.16, 0.26] | 0.09 [0.04, 0.15] | 0.09 [0.04, 0.14] | 0.06 [0.03, 0.11] |
| 3 | random_forest | F1 0.29 [0.23, 0.34] | F1 0.25 [0.20, 0.29] | F1 0.24 [0.19, 0.29] | 0.14 [0.08, 0.20] | 0.10 [0.05, 0.20] | 0.12 [0.06, 0.22] |
| 3 | hgb | F1 0.30 [0.25, 0.35] | F1 0.23 [0.19, 0.28] | F1 0.22 [0.17, 0.28] | 0.16 [0.10, 0.22] | 0.15 [0.09, 0.21] | 0.14 [0.07, 0.20] |
| 5 | traffic_change | F1 0.19 [0.15, 0.24] | F1 0.19 [0.15, 0.22] | F1 0.17 [0.12, 0.21] | 0.06 [0.02, 0.12] | 0.06 [0.01, 0.10] | 0.03 [0.01, 0.07] |
| 5 | logreg | F1 0.22 [0.16, 0.27] | F1 0.20 [0.16, 0.24] | F1 0.17 [0.13, 0.21] | 0.07 [0.03, 0.11] | 0.06 [0.02, 0.10] | 0.06 [0.02, 0.11] |
| 5 | random_forest | F1 0.22 [0.16, 0.27] | F1 0.21 [0.16, 0.25] | F1 0.19 [0.14, 0.24] | 0.09 [0.04, 0.14] | 0.07 [0.03, 0.12] | 0.09 [0.05, 0.15] |
| 5 | hgb | F1 0.20 [0.15, 0.25] | F1 0.20 [0.15, 0.25] | F1 0.20 [0.15, 0.26] | 0.12 [0.07, 0.17] | 0.10 [0.05, 0.15] | 0.11 [0.05, 0.16] |

### webex (onsets: shift 0: 47, shift 1: 44, shift 2: 41)

| h (s) | method | F1, shift 0 | F1, shift 1 (primary) | F1, shift 2 | recall@20 FA/h, shift 0 | recall@20 FA/h, shift 1 (primary) | recall@20 FA/h, shift 2 |
|---|---|---|---|---|---|---|---|
| 1 | traffic_change | F1 0.11 [0.07, 0.16] | F1 0.07 [0.04, 0.11] | F1 0.10 [0.06, 0.15] | 0.00 [0.00, 0.04] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 1 | logreg | F1 0.29 [0.19, 0.37] | F1 0.34 [0.22, 0.44] | F1 0.25 [0.16, 0.32] | 0.40 [0.25, 0.58] | 0.39 [0.22, 0.51] | 0.34 [0.19, 0.57] |
| 1 | random_forest | F1 0.34 [0.22, 0.44] | F1 0.28 [0.19, 0.37] | F1 0.28 [0.18, 0.38] | 0.38 [0.25, 0.60] | 0.39 [0.24, 0.55] | 0.34 [0.21, 0.49] |
| 1 | hgb | F1 0.30 [0.21, 0.37] | F1 0.25 [0.15, 0.34] | F1 0.32 [0.22, 0.42] | 0.38 [0.24, 0.52] | 0.25 [0.16, 0.48] | 0.32 [0.20, 0.58] |
| 3 | traffic_change | F1 0.07 [0.04, 0.10] | F1 0.07 [0.04, 0.10] | F1 0.06 [0.03, 0.09] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 3 | logreg | F1 0.24 [0.15, 0.31] | F1 0.27 [0.17, 0.35] | F1 0.26 [0.16, 0.35] | 0.40 [0.23, 0.54] | 0.34 [0.19, 0.46] | 0.29 [0.16, 0.49] |
| 3 | random_forest | F1 0.32 [0.22, 0.40] | F1 0.30 [0.21, 0.38] | F1 0.24 [0.14, 0.33] | 0.38 [0.25, 0.55] | 0.34 [0.24, 0.50] | 0.34 [0.19, 0.49] |
| 3 | hgb | F1 0.19 [0.12, 0.25] | F1 0.24 [0.15, 0.31] | F1 0.26 [0.14, 0.37] | 0.26 [0.15, 0.42] | 0.27 [0.17, 0.47] | 0.27 [0.13, 0.44] |
| 5 | traffic_change | F1 0.05 [0.03, 0.08] | F1 0.06 [0.03, 0.09] | F1 0.04 [0.01, 0.07] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 5 | logreg | F1 0.23 [0.15, 0.30] | F1 0.22 [0.13, 0.29] | F1 0.22 [0.14, 0.29] | 0.32 [0.11, 0.47] | 0.32 [0.17, 0.44] | 0.27 [0.11, 0.40] |
| 5 | random_forest | F1 0.25 [0.16, 0.32] | F1 0.21 [0.12, 0.29] | F1 0.16 [0.09, 0.23] | 0.32 [0.17, 0.46] | 0.27 [0.17, 0.42] | 0.32 [0.12, 0.45] |
| 5 | hgb | F1 0.21 [0.09, 0.29] | F1 0.20 [0.12, 0.29] | F1 0.10 [0.05, 0.17] | 0.21 [0.08, 0.36] | 0.23 [0.12, 0.38] | 0.15 [0.05, 0.26] |

The calibrated shift is 1. At h = 1:
- **Meet:** random forest falls from 0.54 (shift 0) to 0.43 (1) to 0.32 (2), and gradient boosting from
  0.51 to 0.41 to 0.32.
- **Teams:** random forest falls from 0.38 to 0.31 to 0.30.
- **Webex:** no consistent direction (logistic regression 0.29 / 0.34 / 0.25).

Some of Meet's apparent early warning is still label timing, and the alignment has to be fixed before
any number is quoted. Onset counts differ slightly across shifts.

### 7.6 Label-lag diagnostic (downlink bytes vs corrected fps, unshifted)

Best lag between downlink byte rate and the counter fps (negative: fps changes after the traffic). The
counter convention alone puts the fps 1 s late (section 6.3), so -1 is the expected value:

| dataset | app | calls | calls with a lag | -3 | -2 | -1 | +0 | +1 | +2 | +3 |
|---|---|---|---|---|---|---|---|---|---|---|
| in_lab | meet | 299 | 299 | 38 | 98 | 73 | 21 | 34 | 19 | 16 |
| in_lab | teams | 291 | 288 | 0 | 8 | 146 | 24 | 18 | 17 | 75 |
| in_lab | webex | 299 | 280 | 67 | 4 | 117 | 22 | 29 | 23 | 18 |

Over +-10 s:

| dataset | app | calls | calls with a lag | <= -6 | -5..-4 | -3 | -2 | -1 | 0 | +1 | +2 | +3 | +4..+5 | >= +6 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| in_lab | meet | 299 | 299 | 24 | 8 | 25 | 75 | 60 | 9 | 20 | 6 | 2 | 21 | 49 |
| in_lab | teams | 291 | 288 | 5 | 0 | 0 | 8 | 136 | 22 | 17 | 9 | 5 | 43 | 43 |
| in_lab | webex | 299 | 280 | 24 | 39 | 26 | 2 | 86 | 13 | 22 | 8 | 3 | 20 | 37 |

- **Teams:** 136 of 288 calls sit exactly at -1. A second group of 86 calls has fps changing 4 s or more
  *before* the downlink bytes.
- **Meet:** 135 of 299 calls sit at -1 or -2, with long tails both ways.
- **Webex:** 86 calls at -1, but also 65 at -3 to -5.
- Whole-call correlation picks one lag per call; it does not show that the lag holds at each onset.

### 7.7 Why the traffic rule recalls nothing at low false-alarm rates

Ties are not the cause: scores near the top are distinct, and only 1 (Meet), 11 (Teams) and 10 (Webex)
valid seconds score exactly 1 (`14_traffic_rule_diag.py`, downlink, shift 1).

| app | valid seconds | distinct scores | seconds at score 0 | seconds at score 1 | max score | top-40 seconds: onset follows in 1-10 s / in a call with no onset / distinct calls |
|---|---|---|---|---|---|---|
| meet | 7473 | 3342 | 4132 | 1 | 1.00 | 0 / 38 / 26 |
| teams | 11653 | 5530 | 6114 | 11 | 1.00 | 3 / 27 / 26 |
| webex | 11028 | 4960 | 6057 | 10 | 1.00 | 0 / 40 / 16 |

Pooled curve at the top score quantiles (h = 1):

| app | score quantile | threshold | alarms | warned / onsets | FA/h |
|---|---|---|---|---|---|
| meet | 0.9995 | 0.884 | 4 | 0/74 | 1.9 |
| meet | 0.9990 | 0.861 | 7 | 0/74 | 3.4 |
| meet | 0.9980 | 0.838 | 13 | 0/74 | 6.3 |
| meet | 0.9950 | 0.795 | 25 | 0/74 | 12.0 |
| meet | 0.9900 | 0.729 | 42 | 0/74 | 20.2 |
| meet | 0.9800 | 0.635 | 61 | 1/74 | 28.9 |
| meet | 0.9700 | 0.529 | 84 | 5/74 | 38.1 |
| meet | 0.9500 | 0.406 | 126 | 15/74 | 53.5 |
| meet | 0.9000 | 0.206 | 238 | 30/74 | 100.2 |
| teams | 0.9995 | 1.000 | 11 | 1/136 | 3.1 |
| teams | 0.9990 | 0.998 | 12 | 1/136 | 3.4 |
| teams | 0.9980 | 0.985 | 16 | 2/136 | 4.3 |
| teams | 0.9950 | 0.798 | 42 | 6/136 | 11.1 |
| teams | 0.9900 | 0.696 | 76 | 16/136 | 18.5 |
| teams | 0.9800 | 0.586 | 128 | 23/136 | 32.4 |
| teams | 0.9700 | 0.511 | 173 | 30/136 | 44.2 |
| teams | 0.9500 | 0.410 | 234 | 43/136 | 59.0 |
| teams | 0.9000 | 0.229 | 396 | 69/136 | 101.0 |
| webex | 0.9995 | 1.000 | 6 | 0/44 | 2.0 |
| webex | 0.9990 | 0.987 | 7 | 0/44 | 2.3 |
| webex | 0.9980 | 0.809 | 13 | 0/44 | 4.2 |
| webex | 0.9950 | 0.573 | 37 | 0/44 | 12.1 |
| webex | 0.9900 | 0.440 | 79 | 0/44 | 25.8 |
| webex | 0.9800 | 0.324 | 143 | 5/44 | 45.0 |
| webex | 0.9700 | 0.227 | 195 | 9/44 | 60.7 |
| webex | 0.9500 | 0.129 | 275 | 20/44 | 83.2 |
| webex | 0.9000 | 0.064 | 529 | 27/44 | 163.9 |

Meet's and Webex's largest downlink byte-rate drops are in calls without any onset (38 of 40 and 40 of
40), and none is followed by an onset within 1-10 s. Large relative byte drops are mostly not
frame-rate drops. The score was therefore not changed.

## 8. Additional experiments (downlink features, shift 1)

Same folds (repeat-0 seed), masks, threshold rule, scoring and bootstrap as section 7, via
`cv_helpers.py`.

### 8.1 Estimator baseline: estimate the frame rate, then alarm on the estimate

A gradient-boosting regressor estimates the current fps from the same causal features. Its estimate is
run through the onset logic (own baseline; flag when the estimate is <= 0.6 x baseline).
`estimator_rule` alarms on every flagged second with no tuning; `estimator_score` thresholds
`1 - estimate/baseline` on validation (`10_estimator_baseline.py`).

| app | h (s) | method | warned / onsets | false alarms | F1 | FA/h | recall@20 FA/h | F1 minus random forest |
|---|---|---|---|---|---|---|---|---|
| meet | 1 | estimator_rule | 14/74 | 23 | 0.25 [0.14, 0.37] | 11.1 | -- | -0.18 [-0.31, -0.04] |
| meet | 3 | estimator_rule | 8/74 | 29 | 0.14 [0.06, 0.24] | 14.0 | -- | -0.14 [-0.24, -0.02] |
| meet | 5 | estimator_rule | 4/74 | 33 | 0.07 [0.01, 0.15] | 15.9 | -- | -0.10 [-0.20, +0.01] |
| meet | 1 | estimator_score | 21/74 | 72 | 0.25 [0.16, 0.34] | 34.7 | 0.24 [0.08, 0.36] | -0.18 [-0.29, -0.06] |
| meet | 3 | estimator_score | 10/74 | 81 | 0.12 [0.05, 0.19] | 39.0 | 0.07 [0.03, 0.20] | -0.16 [-0.25, -0.07] |
| meet | 5 | estimator_score | 24/74 | 366 | 0.10 [0.07, 0.14] | 176.3 | 0.04 [0.00, 0.11] | -0.07 [-0.15, +0.01] |
| meet | 1 | random_forest | 33/74 | 47 | 0.43 [0.33, 0.52] | 22.6 | 0.49 [0.27, 0.61] | -- |
| meet | 3 | random_forest | 29/74 | 104 | 0.28 [0.19, 0.36] | 50.1 | 0.19 [0.10, 0.29] | -- |
| meet | 5 | random_forest | 13/74 | 62 | 0.17 [0.09, 0.26] | 29.9 | 0.11 [0.04, 0.18] | -- |
| meet |  | regressor MAE 1.61 fps |  |  |  |  |  |  |
| teams | 1 | estimator_rule | 27/136 | 66 | 0.24 [0.16, 0.31] | 20.4 | -- | -0.08 [-0.17, +0.01] |
| teams | 3 | estimator_rule | 16/136 | 77 | 0.14 [0.08, 0.20] | 23.8 | -- | -0.11 [-0.18, -0.03] |
| teams | 5 | estimator_rule | 14/136 | 79 | 0.12 [0.06, 0.18] | 24.4 | -- | -0.08 [-0.15, -0.02] |
| teams | 1 | estimator_score | 49/136 | 171 | 0.28 [0.21, 0.33] | 52.8 | 0.13 [0.08, 0.26] | -0.04 [-0.11, +0.02] |
| teams | 3 | estimator_score | 28/136 | 152 | 0.18 [0.12, 0.23] | 47.0 | 0.07 [0.02, 0.14] | -0.07 [-0.13, -0.01] |
| teams | 5 | estimator_score | 19/136 | 142 | 0.13 [0.08, 0.18] | 43.9 | 0.06 [0.01, 0.11] | -0.08 [-0.13, -0.03] |
| teams | 1 | random_forest | 62/136 | 196 | 0.31 [0.26, 0.37] | 60.6 | 0.14 [0.08, 0.22] | -- |
| teams | 3 | random_forest | 63/136 | 315 | 0.25 [0.20, 0.29] | 97.3 | 0.10 [0.05, 0.20] | -- |
| teams | 5 | random_forest | 50/136 | 301 | 0.21 [0.16, 0.25] | 93.0 | 0.07 [0.03, 0.12] | -- |
| teams |  | regressor MAE 2.29 fps |  |  |  |  |  |  |
| webex | 1 | estimator_rule | 5/44 | 25 | 0.14 [0.03, 0.26] | 8.2 | -- | -0.15 [-0.28, -0.02] |
| webex | 3 | estimator_rule | 4/44 | 26 | 0.11 [0.00, 0.22] | 8.5 | -- | -0.19 [-0.29, -0.09] |
| webex | 5 | estimator_rule | 2/44 | 28 | 0.05 [0.00, 0.13] | 9.1 | -- | -0.15 [-0.24, -0.07] |
| webex | 1 | estimator_score | 16/44 | 462 | 0.06 [0.03, 0.09] | 150.8 | 0.11 [0.02, 0.24] | -0.22 [-0.31, -0.13] |
| webex | 3 | estimator_score | 17/44 | 583 | 0.05 [0.03, 0.08] | 190.3 | 0.09 [0.00, 0.20] | -0.25 [-0.33, -0.17] |
| webex | 5 | estimator_score | 11/44 | 441 | 0.04 [0.02, 0.07] | 144.0 | 0.05 [0.00, 0.12] | -0.16 [-0.24, -0.08] |
| webex | 1 | random_forest | 13/44 | 35 | 0.28 [0.19, 0.37] | 11.4 | 0.39 [0.24, 0.55] | -- |
| webex | 3 | random_forest | 16/44 | 46 | 0.30 [0.21, 0.38] | 15.0 | 0.34 [0.24, 0.50] | -- |
| webex | 5 | random_forest | 12/44 | 60 | 0.21 [0.12, 0.29] | 19.6 | 0.27 [0.17, 0.42] | -- |
| webex |  | regressor MAE 2.57 fps |  |  |  |  |  |  |

- **The direct model wins on Meet and Webex.** h = 1 random forest beats the fixed rule on the estimate
  by 0.18 F1 [0.04, 0.31] on Meet and 0.15 [0.02, 0.28] on Webex. On Meet it also beats the tuned score
  by 0.18 [0.06, 0.29]. This holds even though the fps estimate is close (mean absolute error 1.61 fps
  Meet, 2.57 Webex).
- **Teams is a tie at h = 1.** The fixed rule gets F1 0.24 at 20.4 false alarms/hour against random
  forest's 0.31 at 60.6 (difference -0.08 [-0.17, +0.01]), so it is a cheaper operating point with similar
  F1. At h = 3 and 5 the direct model is better (CIs exclude 0).
- The random forest here reproduces section 7 exactly (Meet h = 1: F1 0.43 at 22.6 false alarms/hour),
  which checks the shared code.

### 8.2 Feature importance (Meet, h = 1)

Families: rate (packet/byte counts and their context, silent seconds), packet size, inter-arrival,
bursts. With downlink features there is no uplink family.
- *Permutation:* one family's test-row columns are shuffled together; the threshold is unchanged.
- *Drop:* the model is retrained without that family.

Losses are paired bootstrap differences against the full model (`09_feature_importance.py`).

| model | variant | features (permuted or kept) | F1 | F1 loss vs full | recall@20 FA/h | recall@20 loss vs full | FA/h |
|---|---|---|---|---|---|---|---|
| random_forest | full | 32 | 0.43 [0.33, 0.52] | -- | 0.49 | -- | 22.6 |
| random_forest | perm:rate (pkts/bytes) | 13 | 0.20 [0.10, 0.30] | +0.23 [+0.12, +0.34] | 0.24 | +0.24 [+0.03, +0.35] | 8.2 |
| random_forest | perm:packet size | 5 | 0.41 [0.32, 0.50] | +0.02 [-0.04, +0.08] | 0.46 | +0.03 [-0.16, +0.11] | 21.7 |
| random_forest | perm:inter-arrival | 8 | 0.21 [0.10, 0.31] | +0.22 [+0.12, +0.34] | 0.30 | +0.19 [-0.03, +0.29] | 10.6 |
| random_forest | perm:bursts | 6 | 0.35 [0.25, 0.44] | +0.08 [+0.00, +0.17] | 0.36 | +0.12 [-0.09, +0.19] | 12.5 |
| random_forest | drop:rate (pkts/bytes) | 19 | 0.42 [0.33, 0.51] | +0.01 [-0.06, +0.07] | 0.42 | +0.07 [-0.12, +0.14] | 23.6 |
| random_forest | drop:packet size | 27 | 0.45 [0.36, 0.54] | -0.02 [-0.08, +0.03] | 0.49 | +0.00 [-0.15, +0.18] | 20.2 |
| random_forest | drop:inter-arrival | 24 | 0.39 [0.30, 0.47] | +0.04 [-0.02, +0.11] | 0.45 | +0.04 [-0.11, +0.17] | 28.9 |
| random_forest | drop:bursts | 26 | 0.47 [0.37, 0.56] | -0.04 [-0.09, +0.01] | 0.49 | +0.00 [-0.13, +0.16] | 18.3 |
| hgb | full | 32 | 0.41 [0.33, 0.49] | -- | 0.36 | -- | 27.0 |
| hgb | perm:rate (pkts/bytes) | 13 | 0.17 [0.09, 0.26] | +0.24 [+0.13, +0.34] | 0.16 | +0.20 [+0.08, +0.36] | 14.9 |
| hgb | perm:packet size | 5 | 0.36 [0.26, 0.45] | +0.05 [-0.01, +0.12] | 0.35 | +0.01 [-0.07, +0.16] | 27.5 |
| hgb | perm:inter-arrival | 8 | 0.23 [0.13, 0.33] | +0.18 [+0.09, +0.28] | 0.19 | +0.18 [+0.09, +0.35] | 15.9 |
| hgb | perm:bursts | 6 | 0.31 [0.22, 0.40] | +0.10 [+0.02, +0.18] | 0.31 | +0.05 [-0.03, +0.23] | 24.1 |
| hgb | drop:rate (pkts/bytes) | 19 | 0.42 [0.32, 0.51] | -0.00 [-0.08, +0.07] | 0.36 | +0.00 [-0.11, +0.16] | 21.2 |
| hgb | drop:packet size | 27 | 0.42 [0.33, 0.51] | -0.01 [-0.07, +0.05] | 0.34 | +0.03 [-0.12, +0.16] | 25.1 |
| hgb | drop:inter-arrival | 24 | 0.37 [0.27, 0.46] | +0.05 [-0.02, +0.13] | 0.34 | +0.03 [-0.05, +0.18] | 20.2 |
| hgb | drop:bursts | 26 | 0.40 [0.31, 0.49] | +0.01 [-0.06, +0.07] | 0.35 | +0.01 [-0.06, +0.16] | 25.5 |

- **Permutation:** shuffling the rate family or the inter-arrival family costs about 0.2 F1 for both
  models (random forest 0.23 and 0.22, gradient boosting 0.24 and 0.18; all CIs exclude 0). Bursts matter
  less (0.08 and 0.10). Packet size barely matters (0.02 and 0.05, CIs include 0).
- **Drop-family retrain:** no single family is indispensable. Every drop changes F1 by at most 0.05, with
  CIs that include 0. Rate and inter-arrival carry largely the same information (packet rate and mean
  inter-arrival time are nearly reciprocal), so a model retrained without one leans on the other.
- One permutation per family and one fold seed; treat differences under about 0.05 as noise.

### 8.3 Meet <-> Teams transfer and a pooled model

Almost every profile is shared by a Meet and a Teams call, so "train on all of one app, drop test calls
whose profile appears in training" would remove 290 of the 291 Teams calls (or 290 of 299 Meet calls). Folds are therefore built over the
union of Meet and Teams profiles: a profile's calls of both apps sit in the same fold, and no test call
shares a profile with a training call. The threshold is chosen on the *source* app's validation fold.
The in-app condition is recomputed on these folds, so its numbers differ slightly from section 7.

Naive leakage removal (train on every source-app call, drop target calls whose profile was in training) would remove 290 Teams test calls (Meet -> Teams) and 290 Meet test calls (Teams -> Meet). With folds built over the union of profiles it removes 0.

| target app | h (s) | model | condition | warned / onsets | F1 | FA/h | F1 vs in-app | recall@20 FA/h | recall@20 vs in-app |
|---|---|---|---|---|---|---|---|---|---|
| meet | 1 | random_forest | in-app | 29/74 | 0.43 [0.33, 0.53] | 14.9 | -- | 0.46 [0.28, 0.57] | -- |
| meet | 3 | random_forest | in-app | 22/74 | 0.26 [0.18, 0.34] | 35.6 | -- | 0.19 [0.10, 0.29] | -- |
| meet | 5 | random_forest | in-app | 15/74 | 0.18 [0.11, 0.26] | 35.6 | -- | 0.12 [0.06, 0.20] | -- |
| meet | 1 | hgb | in-app | 32/74 | 0.42 [0.32, 0.51] | 22.6 | -- | 0.34 [0.24, 0.48] | -- |
| meet | 3 | hgb | in-app | 20/74 | 0.26 [0.18, 0.36] | 28.4 | -- | 0.19 [0.10, 0.28] | -- |
| meet | 5 | hgb | in-app | 20/74 | 0.17 [0.12, 0.24] | 65.0 | -- | 0.08 [0.03, 0.18] | -- |
| meet | 1 | random_forest | transfer | 22/74 | 0.19 [0.13, 0.25] | 66.5 | -0.24 [-0.34, -0.15] | 0.22 [0.14, 0.33] | -0.24 [-0.33, -0.05] |
| meet | 3 | random_forest | transfer | 7/74 | 0.10 [0.03, 0.17] | 28.4 | -0.16 [-0.23, -0.08] | 0.11 [0.05, 0.19] | -0.08 [-0.17, +0.02] |
| meet | 5 | random_forest | transfer | 23/74 | 0.11 [0.07, 0.15] | 155.1 | -0.07 [-0.16, +0.00] | 0.12 [0.06, 0.20] | +0.00 [-0.09, +0.10] |
| meet | 1 | hgb | transfer | 22/74 | 0.18 [0.11, 0.24] | 74.7 | -0.24 [-0.34, -0.15] | 0.20 [0.11, 0.32] | -0.14 [-0.27, -0.03] |
| meet | 3 | hgb | transfer | 21/74 | 0.15 [0.09, 0.20] | 92.5 | -0.12 [-0.21, -0.02] | 0.05 [0.01, 0.13] | -0.14 [-0.23, -0.03] |
| meet | 5 | hgb | transfer | 20/74 | 0.10 [0.06, 0.15] | 141.1 | -0.07 [-0.15, +0.00] | 0.04 [0.00, 0.11] | -0.04 [-0.15, +0.05] |
| meet | 1 | random_forest | pooled | 36/74 | 0.42 [0.33, 0.50] | 30.3 | -0.02 [-0.08, +0.06] | 0.46 [0.27, 0.57] | +0.00 [-0.14, +0.15] |
| meet | 3 | random_forest | pooled | 20/74 | 0.23 [0.16, 0.31] | 37.1 | -0.02 [-0.09, +0.04] | 0.19 [0.11, 0.28] | +0.00 [-0.05, +0.06] |
| meet | 5 | random_forest | pooled | 21/74 | 0.19 [0.12, 0.26] | 60.7 | +0.01 [-0.05, +0.06] | 0.16 [0.08, 0.26] | +0.04 [-0.01, +0.10] |
| meet | 1 | hgb | pooled | 30/74 | 0.37 [0.27, 0.46] | 28.4 | -0.05 [-0.11, +0.01] | 0.36 [0.26, 0.49] | +0.03 [-0.09, +0.12] |
| meet | 3 | hgb | pooled | 25/74 | 0.26 [0.18, 0.33] | 46.7 | -0.01 [-0.09, +0.08] | 0.23 [0.14, 0.33] | +0.04 [-0.05, +0.13] |
| meet | 5 | hgb | pooled | 18/74 | 0.19 [0.11, 0.26] | 48.2 | +0.01 [-0.05, +0.08] | 0.15 [0.07, 0.23] | +0.07 [-0.02, +0.14] |
| teams | 1 | random_forest | in-app | 51/136 | 0.33 [0.27, 0.39] | 38.3 | -- | 0.17 [0.11, 0.28] | -- |
| teams | 3 | random_forest | in-app | 47/136 | 0.24 [0.19, 0.29] | 66.1 | -- | 0.10 [0.06, 0.21] | -- |
| teams | 5 | random_forest | in-app | 45/136 | 0.21 [0.16, 0.26] | 76.6 | -- | 0.08 [0.04, 0.13] | -- |
| teams | 1 | hgb | in-app | 57/136 | 0.33 [0.26, 0.40] | 46.0 | -- | 0.21 [0.15, 0.28] | -- |
| teams | 3 | hgb | in-app | 48/136 | 0.24 [0.19, 0.29] | 65.5 | -- | 0.12 [0.07, 0.18] | -- |
| teams | 5 | hgb | in-app | 42/136 | 0.21 [0.16, 0.27] | 66.4 | -- | 0.08 [0.03, 0.13] | -- |
| teams | 1 | random_forest | transfer | 32/136 | 0.28 [0.21, 0.34] | 18.8 | -0.05 [-0.12, +0.02] | 0.17 [0.11, 0.25] | +0.00 [-0.11, +0.08] |
| teams | 3 | random_forest | transfer | 27/136 | 0.23 [0.16, 0.29] | 23.8 | -0.01 [-0.07, +0.05] | 0.15 [0.09, 0.21] | +0.04 [-0.06, +0.12] |
| teams | 5 | random_forest | transfer | 15/136 | 0.11 [0.06, 0.16] | 37.7 | -0.10 [-0.16, -0.04] | 0.10 [0.05, 0.15] | +0.01 [-0.05, +0.08] |
| teams | 1 | hgb | transfer | 22/136 | 0.20 [0.13, 0.27] | 20.1 | -0.14 [-0.22, -0.05] | 0.13 [0.08, 0.19] | -0.07 [-0.16, +0.00] |
| teams | 3 | hgb | transfer | 16/136 | 0.15 [0.09, 0.21] | 18.5 | -0.09 [-0.16, -0.02] | 0.14 [0.09, 0.20] | +0.01 [-0.05, +0.09] |
| teams | 5 | hgb | transfer | 20/136 | 0.14 [0.09, 0.19] | 42.3 | -0.08 [-0.14, -0.01] | 0.10 [0.06, 0.16] | +0.02 [-0.04, +0.10] |
| teams | 1 | random_forest | pooled | 54/136 | 0.31 [0.25, 0.36] | 49.7 | -0.02 [-0.05, +0.01] | 0.15 [0.11, 0.29] | -0.01 [-0.10, +0.07] |
| teams | 3 | random_forest | pooled | 53/136 | 0.28 [0.22, 0.33] | 60.6 | +0.04 [-0.01, +0.08] | 0.12 [0.08, 0.18] | +0.02 [-0.07, +0.05] |
| teams | 5 | random_forest | pooled | 50/136 | 0.21 [0.17, 0.25] | 91.1 | -0.00 [-0.04, +0.03] | 0.09 [0.04, 0.14] | +0.01 [-0.04, +0.05] |
| teams | 1 | hgb | pooled | 52/136 | 0.30 [0.24, 0.35] | 49.1 | -0.03 [-0.08, +0.02] | 0.18 [0.12, 0.24] | -0.03 [-0.10, +0.03] |
| teams | 3 | hgb | pooled | 45/136 | 0.23 [0.18, 0.28] | 65.5 | -0.01 [-0.06, +0.03] | 0.14 [0.07, 0.19] | +0.01 [-0.05, +0.07] |
| teams | 5 | hgb | pooled | 45/136 | 0.24 [0.18, 0.28] | 61.8 | +0.02 [-0.02, +0.06] | 0.07 [0.03, 0.12] | -0.01 [-0.07, +0.05] |

- **Teams -> Meet fails.** At h = 1 both models lose 0.24 F1 against the in-app model ([-0.34, -0.15]) and
  run at 66-75 false alarms/hour. A threshold tuned on Teams does not carry over to Meet.
- **Meet -> Teams is close for random forest.** It loses 0.05 F1 [-0.12, +0.02] at h = 1, at a lower false-alarm
  rate (18.8 against 38.3/hour), with no loss in recall at 20 false alarms/hour. Gradient boosting loses 0.14
  [-0.22, -0.05].
- **Pooling Meet and Teams neither helps nor hurts.** Every pooled-vs-in-app difference is between -0.05 and
  +0.04 F1, with CIs that include 0.
- In-app numbers on these union folds are close to section 7 (Meet random forest h = 1: 0.43; Teams 0.33).

### 8.4 Impairment profiles

The dataset ships no description of the profile ids (folder name `<date>_<app>_f1_..._f7`).
`12_decode_profiles.py` splits them into seven integer fields and correlates each with measured
quantities (here with the `both` variant, so uplink rates are real):

| field | min | median | max | distinct | zero | rho with mean downlink kbps | rho with median fps | rho with onset count | rho with call length |
|---|---|---|---|---|---|---|---|---|---|
| f1 | 12 | 1285 | 12590 | 282 | 0% | +0.62 | +0.70 | -0.06 | +0.04 |
| f2 | 8 | 345 | 9904 | 254 | 0% | +0.57 | +0.65 | -0.04 | +0.03 |
| f3 | 0 | 62 | 1038 | 168 | 1% | -0.03 | -0.10 | +0.23 | -0.03 |
| f4 | 0 | 7 | 909 | 103 | 12% | -0.02 | -0.10 | +0.25 | -0.04 |
| f5 | 0 | 0 | 6 | 5 | 89% | -0.11 | -0.15 | +0.05 | -0.05 |
| f6 | 21 | 43 | 58 | 31 | 0% | -0.07 | -0.06 | -0.03 | +0.36 |
| f7 | 1 | 149 | 300 | 300 | 0% | -0.08 | -0.08 | +0.06 | -0.08 |

Inferred meanings, **not documented by the dataset**:
- **f1 and f2:** throughput-like. They correlate with downlink rate (+0.62, +0.57) and median fps
  (+0.70, +0.65).
- **f3 and f4:** latency/jitter-like, with weak positive correlation with onset count (+0.23, +0.25).
- **f5:** loss-like (0-6, zero in 89% of calls).
- **f6:** unknown (+0.36 with call length).
- **f7:** an index from 1 to 300.

Results split by profile group (random forest, h = 1, in-app condition of section 8.3):

| app | profile group | calls | onsets | onsets per monitored hour | warned / onsets | recall | FA/h |
|---|---|---|---|---|---|---|---|
| meet | all | 299 | 74 | 35.6 | 29/74 | 0.39 | 14.9 |
| meet | throughput field f1 low (<= 539) | 100 | 18 | 25.4 | 8/18 | 0.44 | 8.5 |
| meet | throughput field f1 mid | 99 | 31 | 46.0 | 10/31 | 0.32 | 19.3 |
| meet | throughput field f1 high (> 2734) | 100 | 25 | 36.0 | 11/25 | 0.44 | 17.3 |
| meet | latency field f3 low (<= 32) | 103 | 18 | 23.9 | 3/18 | 0.17 | 2.7 |
| meet | latency field f3 mid | 96 | 14 | 19.8 | 5/14 | 0.36 | 14.2 |
| meet | latency field f3 high (> 101) | 100 | 42 | 68.1 | 21/42 | 0.50 | 30.8 |
| meet | loss field f5 = 0 | 267 | 66 | 35.7 | 24/66 | 0.36 | 13.5 |
| meet | loss field f5 > 0 | 32 | 8 | 35.1 | 5/8 | 0.62 | 26.3 |
| teams | all | 291 | 136 | 42.0 | 51/136 | 0.38 | 38.3 |
| teams | throughput field f1 low (<= 545) | 97 | 76 | 76.6 | 32/76 | 0.42 | 81.7 |
| teams | throughput field f1 mid | 97 | 37 | 34.7 | 13/37 | 0.35 | 28.1 |
| teams | throughput field f1 high (> 2719) | 97 | 23 | 19.5 | 6/23 | 0.26 | 11.0 |
| teams | latency field f3 low (<= 32) | 100 | 30 | 26.3 | 10/30 | 0.33 | 28.0 |
| teams | latency field f3 mid | 95 | 28 | 24.6 | 11/28 | 0.39 | 24.6 |
| teams | latency field f3 high (> 100) | 96 | 78 | 81.4 | 30/78 | 0.38 | 66.8 |
| teams | loss field f5 = 0 | 260 | 114 | 39.2 | 46/114 | 0.40 | 37.5 |
| teams | loss field f5 > 0 | 31 | 22 | 66.9 | 5/22 | 0.23 | 45.6 |

These are counts, without CIs, and groups are small; read them as descriptive.
- **Meet:** onsets concentrate in high-latency profiles (42 of 74 onsets, f3 > 101), and that is where
  recall is highest (21 of 42, 0.50). In low-latency profiles it is 3 of 18.
- **Teams:** onsets concentrate in low-throughput (76 of 136, f1 <= 545) and high-latency (78) profiles.
  Recall is lowest in high-throughput profiles (6 of 23).
- Profiles with non-zero loss are few (32 Meet and 31 Teams calls).

### 8.5 Frame height and bitrate as alternative labels

`13_alt_labels.py` applies the same onset rule to `frameHeight` and `[bytesReceived_in_bits/s]` of the
inbound video track, and to the corrected counter fps (shift 0):

| app | label series | calls | hours | onsets | calls with an onset | onsets/h | onsets within 3 s of an fps onset |
|---|---|---|---|---|---|---|---|
| meet | fps | 299 | 3.16 | 79 | 68 | 25.02 |  |
| meet | frame_height | 299 | 3.16 | 2 | 2 | 0.63 | 0 |
| meet | bitrate_kbps | 299 | 3.16 | 46 | 40 | 14.57 | 35 |
| meet | any of the three | 299 |  |  | 76 |  |  |
| teams | fps | 291 | 4.42 | 138 | 87 | 31.20 |  |
| teams | frame_height | 291 | 4.42 | 88 | 86 | 19.90 | 17 |
| teams | bitrate_kbps | 291 | 4.42 | 192 | 119 | 43.41 | 60 |
| teams | any of the three | 291 |  |  | 145 |  |  |
| webex | fps | 280 | 3.80 | 47 | 38 | 12.35 |  |
| webex | frame_height | 280 | 3.80 | 1 | 1 | 0.26 | 0 |
| webex | bitrate_kbps | 280 | 3.80 | 11 | 8 | 2.89 | 1 |
| webex | any of the three | 280 |  |  | 45 |  |  |

Webex's revival comes from the frame-rate fix, not from resolution or bitrate: it has 1 frame-height
onset and 11 bitrate onsets, against 47 frame-rate onsets. 20 Webex calls (23 overall) have no
`framesPerSecond` series and are skipped by this script.

### 8.6 Preliminary warning-budget finding (external, not reproduced here)

Supplied by the author from a separate preliminary analysis of 24 Microsoft sample calls containing 7
capacity drops. The data and code are **not** in this repository. After a capacity drop, the median
delay was 0.18 s to a queuing-delay rise, 0.42 s to a receive-rate drop and 0.60 s to a video-quality
drop. If this holds, network-visible signs lead the quality drop by only a few tenths of a second,
consistent with the steep loss of recall from h = 1 to h = 5 and with the alignment sensitivity in
section 7.5.

## 9. What traffic looks like before an onset (precursor plots; downlink, shift 1)

Figures: `results/precursors_meet.png` (34 event windows, 85 controls), `results/precursors_teams.png`
(82 and 408) and `results/precursors_webex.png` (33 and 160). Controls come from all calls, are
matched on time since call start (+-2 s), contain only valid seconds, and have no onset from 10 s
before to 10 s after their end. Values are relative to each window's first-5-second median.

- **Meet:** in the last 2 s, packet and byte rates fall to 0.90-0.93 and mean inter-arrival time rises
  to 1.20-1.22, against controls at 1.09-1.10 and 0.97. A one-second spike at -4 s (rates about 1.4) is
  probably a few calls.
- **Teams:** a gradual slide from about 5 s before onset. In the last second byte rate is 0.82 and
  packet rate 0.87, against controls at 1.00 and 1.08.
- **Webex:** no visible precursor. Event and control curves overlap (byte rate 1.07 vs 1.00 in the last
  second), although the models do find a signal (section 7.3), presumably in combinations the averages
  hide.
- **Compared with the frozen plots:** at shift 0 with mixed traffic, Meet's byte rate fell to 0.65 in the
  last second. Much of that steep drop was the degradation itself appearing 1 s early because of the
  label timing.
- Windows from one call are not independent.

## 10. Corrections to earlier reports

Two corrections each changed every number:

1. **Scoring was not one-to-one** (fixed earlier on 2026-10-16). One alarm could credit several onsets and
   duplicate alarms were silently ignored, while I had described the rule as one-to-one. Scoring is
   now strictly one-to-one with the recovery mask.
2. **Direction and label timing** (this report). (a) Hashed IP addresses meant every packet was counted as
   downlink, so all features mixed both directions and the "uplink" features were zero. (b) The frame-rate
   label dropped the seconds Chrome did not report, mostly freezes, and shifted later labels earlier.
   (c) No alignment calibration had been done. Fixes: client identification with a peer-count
   tie-break, a counter-based frame rate on the full grid, and a calibrated 1 s shift. Onsets rose from
   60 / 69 / 2 to 74 / 136 / 44 (Meet / Teams / Webex), Webex entered the analysis, and Meet h = 1 random
   forest F1 moved from 0.50 to 0.43.

Other corrections:
- Teams' traffic rule "beating" the learned models (five random splits) was a tie under pooled CV.
- The RTP-feature lift reported in an early run was within noise and is not claimed.
- A first Teams CV run had unbalanced folds and was discarded.
- The precursor controls used to come only from calls with an onset; they are now drawn from all calls
  and time-matched.

## 11. Limitations and open items

- **Small samples:** 74 / 136 / 44 onsets; several method differences are not resolvable.
- **One dataset,** in-lab, emulated impairments.
- **Meet's direction and alignment are the least certain:** weak lag-0 agreement with the label bitrate,
  wide offset spread, and 55 calls where downlink does not track the label better than uplink.
- **Profile meanings are inferred** (section 8.4).
- **Not rerun under the corrected pipeline:** the recovery-tail sensitivity (11 Meet, 16 Teams and 0
  Webex onsets now start inside a recovery tail and are kept), the event-definition sweep, the RTP
  comparison, and the real-world durations (unaffected).
- `StratifiedGroupKFold` with an inner split, repo restructure and `config.yaml` were not done.
- The label-shift check shows the timing effect; the calibration fixes the convention offset but not
  per-call variation.

## 12. Reproducing

```
python -m unittest discover -s tests -v
python 15_direction_check.py --manifest manifest.csv                     # client, direction check, offset calibration
python 16_build_caches.py --manifest manifest.csv --cache <cache>        # <cache>_down, _up, _both
python 17_onset_audit_corrected.py --manifest manifest.csv --cache <cache>
bash run_direction_rerun.sh <cache>                                      # Meet/Teams CV: down shifts 0/1/2, up and both at 1
python 05_cv_eval.py --manifest manifest.csv --app webex --variant down --label-shift 1 --repeats 2 --boot 1000 --out results/ --cache <cache>   (and shifts 0/2, --variant up/both into results/var_up, results/var_both)
python 08_lag_table.py --manifest manifest.csv --cache <cache> --variant down     (and --max-lag 10 --name lag_table_pm10.csv)
python 14_traffic_rule_diag.py --manifest manifest.csv --cache <cache> --variant down --label-shift 1
python 04_precursors.py --manifest manifest.csv --app meet --dataset in_lab --out results --cache <cache> --variant down --label-shift 1   (and teams, webex)
python 09_feature_importance.py --manifest manifest.csv --cache <cache> --app meet --h 1 --variant down --label-shift 1
python 10_estimator_baseline.py --manifest manifest.csv --cache <cache> --app meet --variant down --label-shift 1   (and teams, webex)
python 11_transfer.py --manifest manifest.csv --cache <cache> --variant down --shift-meet 1 --shift-teams 1
python 12_decode_profiles.py --manifest manifest.csv --cache <cache> --variant both
python 13_alt_labels.py --manifest manifest.csv
python 06_make_tables.py results
python 07_build_report.py
```

`--variant combined` with the original cache reproduces the frozen results. Each run writes a
`*_meta.json` (arguments, seeds, constants, library versions, git commit or `no-commit`). Seeds: folds
and random scores `2000 + repeat`, bootstrap `12345`.
