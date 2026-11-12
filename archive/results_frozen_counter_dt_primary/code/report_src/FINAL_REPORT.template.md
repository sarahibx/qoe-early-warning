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

{{onsetaudit}}

The original labels lost seconds (section 6) and with them most freezes. The corrected counter-based
labels give 74 Meet, 136 Teams and 44 Webex onsets at the calibrated shift. That puts Webex (38 calls
with an onset) over the >= 20 calls-with-an-onset bar for analysis, so it is now included.

### 3.2 Original audit (original labels, mixed directions; kept for reference)

{{audit}}

RTP fields are usable (>= 90% of UDP packets) in almost no call. The RTP-versus-IP/UDP comparison was
not rerun.

## 4. Why the real-world data is out of scope

{{duration}}

No real-world call reaches 30 s, but the onset definition needs 10 s of startup plus a 10 s baseline
before it can fire. The clips are also not parts of a longer call: for 0 of the roughly 2,900
consecutive clip pairs within a client folder does the next clip start within 5 s of the previous one
ending; the median gap is about 30 min (Webex) to 1.5-2 h (Meet, Teams). (Durations come from the
original labels; the conclusion does not depend on the label fix.)

## 5. Event-definition sweep (original labels; not rerun)

Events per hour under variants of the definition, pooling in-lab and real-world calls per app, computed
with the original labels:

{{sweep}}

Under the corrected labels Webex is no longer near zero (section 3.1); the sweep was not rerun.

## 6. Evaluation protocol

### 6.1 Direction: identifying the client in hashed captures

The packet CSVs carry hashed IP addresses, so the original loader never found the client and treated
every packet as downlink. The corrected loader (`qoe_common.identify_client`, checked by
`15_direction_check.py`) picks as client the address present in the most packets. When a relay is
present in nearly as many (>= 95% of the client's share), it picks the candidate with more distinct
peers: the client talks to 4-5 addresses, the relay to 0-1. Packets that do not involve the client are
dropped.

{{dircheck}}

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

{{calib}}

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

{{section:meet, label shift 1 s (calibrated alignment, primary)}}

The second repeat gives h = 1 F1 0.43-0.45 (random forest) and 0.41 (gradient boosting). Operating
curves: `results/cv_in_lab_meet_shift1_curves.png`. Lead time at the 20 false-alarms/hour validation
budget (h = 1 model):

{{leadcdf:meet}}

### 7.2 Teams (primary: label shift 1 s)

{{section:teams, label shift 1 s (calibrated alignment, primary)}}

In F1, the only paired difference that excludes 0 at h = 1 is random forest over the traffic rule
(+0.07 [+0.01, +0.13]). Every method needs 60-90 false alarms/hour at its F1-optimal threshold. Lead time at the
20/hour budget:

{{leadcdf:teams}}

### 7.3 Webex (primary: label shift 1 s; newly analysable)

{{section:webex, label shift 1 s (calibrated alignment, primary)}}

With 44 onsets the CIs are wide. The learned models beat the traffic rule (paired F1 differences
-0.17 to -0.26 for the rule, all excluding 0) and rate-matched random, but are not separable from each
other. The traffic rule fails completely: all 40 of its largest byte-rate drops are in calls without an
onset (section 7.7). Lead time at the 20/hour budget:

{{leadcdf:webex}}

### 7.4 Feature variants: downlink vs uplink vs both

{{variants}}

- **Downlink beats uplink** wherever there is a signal. At h = 1, Meet random forest gets 0.43 with
  downlink and 0.21 with uplink; Webex logistic regression 0.34 and 0.06. Teams uplink retains more
  (random forest 0.26 vs 0.31).
- **Both directions add nothing reliable.** h = 1 F1 with "both" is within -0.06 to +0.06 of downlink
  for every method and app, with overlapping CIs.

### 7.5 Sensitivity to label alignment (downlink)

{{shiftsens}}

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

{{lag}}

Over +-10 s:

{{lag10}}

- **Teams:** 136 of 288 calls sit exactly at -1. A second group of 86 calls has fps changing 4 s or more
  *before* the downlink bytes.
- **Meet:** 135 of 299 calls sit at -1 or -2, with long tails both ways.
- **Webex:** 86 calls at -1, but also 65 at -3 to -5.
- Whole-call correlation picks one lag per call; it does not show that the lag holds at each onset.

### 7.7 Why the traffic rule recalls nothing at low false-alarm rates

Ties are not the cause: scores near the top are distinct, and only 1 (Meet), 11 (Teams) and 10 (Webex)
valid seconds score exactly 1 (`14_traffic_rule_diag.py`, downlink, shift 1).

{{tcdiag}}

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

{{estimator}}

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

{{featimp}}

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

{{transfer}}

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

{{profiles}}

Inferred meanings, **not documented by the dataset**:
- **f1 and f2:** throughput-like. They correlate with downlink rate (+0.62, +0.57) and median fps
  (+0.70, +0.65).
- **f3 and f4:** latency/jitter-like, with weak positive correlation with onset count (+0.23, +0.25).
- **f5:** loss-like (0-6, zero in 89% of calls).
- **f6:** unknown (+0.36 with call length).
- **f7:** an index from 1 to 300.

Results split by profile group (random forest, h = 1, in-app condition of section 8.3):

{{impsplit}}

These are counts, without CIs, and groups are small; read them as descriptive.
- **Meet:** onsets concentrate in high-latency profiles (42 of 74 onsets, f3 > 101), and that is where
  recall is highest (21 of 42, 0.50). In low-latency profiles it is 3 of 18.
- **Teams:** onsets concentrate in low-throughput (76 of 136, f1 <= 545) and high-latency (78) profiles.
  Recall is lowest in high-throughput profiles (6 of 23).
- Profiles with non-zero loss are few (32 Meet and 31 Teams calls).

### 8.5 Frame height and bitrate as alternative labels

`13_alt_labels.py` applies the same onset rule to `frameHeight` and `[bytesReceived_in_bits/s]` of the
inbound video track, and to the corrected counter fps (shift 0):

{{altlabels}}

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
