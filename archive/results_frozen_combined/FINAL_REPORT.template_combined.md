# Early warning of video-call quality degradation from encrypted traffic: results on the vcaml in-lab data

Status: 2026-10-16. This replaces the earlier `FINAL_REPORT.md` and `PROGRESS_REPORT.md`. Tables are
generated from the saved result files by `07_build_report.py` (nothing in a table is typed by hand);
prose numbers were checked against those tables. The evaluation was redone with grouped 5-fold
cross-validation, and several earlier conclusions changed (section 10).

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
  the earlier scoring was not one-to-one (section 10). Rerunning one-to-one matching with the old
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

{{audit}}

In-lab Meet and Teams are the only app/dataset pairs with >= 20 calls containing an event, so they
are the only ones analysed. RTP fields are usable (>= 90% of UDP packets) in almost no call, and
the RTP-versus-IP/UDP comparison was **not** re-run under the new evaluation (section 10).

## 4. Why the real-world data is out of scope

{{duration}}

No real-world call reaches 30 s, but the onset definition needs 10 s of startup plus a 10 s baseline
before it can fire. The clips are also not parts of a longer call: for 0 of the roughly 2,900
consecutive clip pairs within a client folder does the next clip start within 5 s of the previous
one ending; the median gap is about 30 min (Webex) to 1.5-2 h (Meet, Teams). The clips cannot be
stitched into calls long enough to contain onsets.

## 5. Event-definition sweep

Events per hour under variants of the definition (this table pools in-lab and real-world calls per
app, so real-world's near-zero contribution dilutes it):

{{sweep}}

Meet and Teams yield events under every variant; Webex stays under 1 per hour under all of them.

## 6. Evaluation protocol (script `05_cv_eval.py`)

- **Folds:** grouped 5-fold over groups (in-lab: impairment-profile id, which equals the call within
  an app; 300 profiles are each shared by 2-3 calls across apps), balanced by onset count and call
  count. Test = fold k, validation = fold k+1, training = the other three. Every call is tested
  exactly once, so all 60 (Meet) and 69 (Teams) onsets are scored on pooled predictions.
  *Deviation from the plan:* not `StratifiedGroupKFold` with a 20% inner validation split. Rotating
  folds were used because the greedy builder balances onset counts per fold directly (12 onsets in every
  Meet fold), which `StratifiedGroupKFold` cannot do since it stratifies per-second labels rather than
  onsets per group, and because a whole held-out fold gives each threshold about 12 validation onsets
  from groups that are disjoint from both training and test.
- **Features:** causal per-second packet statistics (rates, sizes, inter-arrival
  statistics, burst counts) plus 3- and 5-second context. A unit test (`tests/test_causal.py`)
  confirms features at second s do not change when later packets are replaced.
  **Direction (found 2026-10-16):** the IP addresses in every packet CSV are hashed, so the loader
  never found the client's private address. Direction was "unknown" for all 3,816 loaded calls, and
  every UDP packet was counted as downlink. All features and all results in this report therefore use
  **both directions combined**, and the "uplink" features are identically zero. That is still a valid
  passive observer at the client's access link, but it is not downlink-only. The client can be
  recovered: in a sample of 12 in-lab calls one hashed address appears in 98-99.8% of UDP packets.
  With that address as the client, the downlink carries 91-99% of the bytes but only 61-93% of the
  packets (Meet about 61-69%), so byte features are nearly downlink while packet-count and
  inter-arrival features mix in substantial uplink traffic. A downlink-only rerun has not been done.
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

{{section:meet, label shift 0 s}}

Operating curves: `results/cv_in_lab_meet_curves.png`. Lead time at the 20 false-alarms/hour
validation budget (h = 1 model):

{{leadcdf:meet}}

### 7.2 Teams

{{section:teams, label shift 0 s}}

Operating curves: `results/cv_in_lab_teams_curves.png`. Lead time at the same budget:

{{leadcdf:teams}}

### 7.3 Sensitivity to label alignment

{{shiftsens}}

Meet's onset count falls with the shift (60, 53, 45) because shifted onsets move into the startup skip
or off the end of short calls, so the shift columns are not on identical onset sets. On Meet, h = 1
F1 drops for both tree models (random forest 0.50 -> 0.40 -> 0.35, gradient boosting 0.54 -> 0.39 ->
0.30) with overlapping intervals at neighbouring shifts, so the size of the drop is uncertain; the
direction is the same for every Meet method. Teams F1 stays within 0.18-0.25 at h = 1 for all methods
at all three shifts (the Teams onset count is 69 at every shift).

### 7.4 Label-lag diagnostic

Best lag between byte rate (all UDP packets, both directions) and fps (negative: fps changes after the traffic change):

{{lag}}

In Meet, 216 of 297 calls (73%) have their best lag at -3, -2 or -1 s, and 130 (44%) at -2 or -3 s:
the fps stat usually changes 1-3 s after the traffic does. The search is clipped at +-3 s so the end
bins pool larger lags, so it was repeated over +-10 s (`results/lag_table_pm10.csv`):

{{lag10}}

- **Teams:** of the 74 calls stuck at +3 in the +-3 search, 18 stay at +3, 21 move to +4, 20 to +5
  and 8 to +6; the other 7 scatter. So about 59 Teams calls have the traffic change 3-5 s *after*
  the fps label, the opposite direction to Meet. Over +-10 s Teams splits 109 negative, 45 zero and
  133 positive.
- **Meet:** the -1/-2 peak holds (130 of 297 calls), and over +-10 s 190 of 297 calls are negative.
  But many Meet calls now pick a lag of 6 s or more in either direction (68 calls). Meet calls are
  only about 38 s long, so at such lags the correlation uses a short overlap and is probably noise.
- Whole-call correlation picks one lag per call; it does not show that the lag holds at each onset.
### 7.5 Sensitivity: onsets that begin during a recovery tail

13 of the 60 Meet onsets and 8 of the 69 Teams onsets begin while the previous episode is still
recovering. Here they are removed (and the 10 s before each is masked, so alarms there are neither true
nor false); one repeat with the same folds:

{{droptail}}

At h = 1 the change is within the intervals for every method and goes both ways (Meet random forest
0.50 -> 0.55, gradient boosting 0.54 -> 0.49; Teams 0.19-0.28 either way). Keeping these onsets does
not inflate the 1-second headline. At h = 3 and 5 Meet F1 falls (random forest 0.42 -> 0.33 and
0.24 -> 0.09); at h = 5 the validation-chosen thresholds for the tree models run at about 105-109 false
alarms/hour on test, so that drop is mostly unstable thresholds on fewer onsets (47).

### 7.6 Why the Meet traffic rule recalls nothing at low false-alarm rates

The traffic rule's score is `clip(1 - bytes_rel10, 0, 1)`. Ties are **not** the cause of its 0.00 recall
at 5-20 false alarms/hour: the scores near the top are all distinct, and no valid second scores exactly 1
(the 55% of seconds tied at 0 sit far below any threshold that matters). Script `14_traffic_rule_diag.py`:

{{tcdiag}}

In Meet, 39 of the 40 largest byte-rate drops are in calls that never have an onset, and none is followed
by an onset within 1-10 s. The first warned onset appears at about 30 false alarms/hour. Meet's biggest
relative byte-rate drops are not frame-rate drops. In Teams the largest drops do precede onsets
(9 of the top 40), which is why the rule is competitive there. Following the instruction to switch to a
continuous score only if ties were the cause, the score was not changed and no table was regenerated.

## 8. Additional experiments

All use the same folds (repeat-0 seed), masks, threshold rule, scoring and bootstrap as section 7
(shared code in `cv_helpers.py`). As a check, the random forest run inside `10_estimator_baseline.py`
reproduces the section 7 Meet numbers exactly (h = 1: F1 0.50, 17.9 false alarms/hour).

### 8.1 Estimator baseline: estimate the frame rate, then alarm on the estimate

A gradient-boosting regressor estimates the *current* fps from the same causal traffic features. Its
estimate is run through the label onset logic (own baseline = median of the last 10 non-flagged
estimated seconds; flag when the estimate is <= 0.6 x that baseline). `estimator_rule` alarms on every
flagged second, with no tuning. `estimator_score` uses `1 - estimate/baseline` with a threshold tuned
on validation (script `10_estimator_baseline.py`).

{{estimator}}

- **Meet:** the estimator is clearly worse than predicting onsets directly, even though its fps estimate is
  close (mean absolute error 1.68 fps). At h = 1 the fixed rule warns 11 of 60 onsets (F1 0.23, 0.27
  below random forest, CI excludes 0); the tuned score reaches 0.36 (0.13 below, CI excludes 0).
- **Teams:** the fixed rule ties random forest (F1 0.22 vs 0.23, difference CI includes 0) but fires 74
  false alarms/hour against 32. Its estimate error is larger (3.74 fps).
- **Reading:** on Meet the direct model gains from being trained on the "onset ahead" target rather than on
  the current frame rate.

### 8.2 Feature importance (Meet, h = 1)

Features are grouped into families: rate (packet and byte counts, their 3/5 s context, silent seconds),
packet size, inter-arrival, bursts and uplink. *Permutation*: the trained model scores test rows with one
family's columns shuffled together (validation scores and threshold untouched). *Drop*: the model is
retrained without that family. Losses are paired bootstrap differences against the full model
(script `09_feature_importance.py`).

{{featimp}}

- **The rate family carries most of what the trained models use.** Permuting it drops F1 from 0.50 to
  0.12 (random forest) and from 0.54 to 0.14 (gradient boosting), and recall at 20 false alarms/hour by
  0.42 and 0.35. Inter-arrival is second (F1 losses of 0.21 and 0.13, CIs exclude 0). Packet size and
  bursts barely matter (losses within +-0.02, CIs include 0).
- **But no family is indispensable.** Retraining without the rate family costs only 0.05 (random
  forest) and 0.04 (gradient boosting) F1, with CIs that include 0. The other families (inter-arrival,
  bursts, sizes) carry largely the same information, which is expected since packet rate and mean
  inter-arrival time are nearly reciprocal. Dropping inter-arrival slightly *improves* random forest
  (F1 0.56; "loss" -0.07 [-0.11, -0.02]); dropping bursts slightly hurts gradient boosting (loss +0.07
  [+0.01, +0.12]).
- **Uplink features are constant zero** (section 6, direction note), so their importance is exactly 0
  by construction, not evidence that uplink traffic is uninformative.
- One permutation per family and one fold seed; treat differences under about 0.05 as noise.

### 8.3 Meet <-> Teams transfer and a pooled model

FOLDS_NOTE

{{transfer}}

TRANSFER_PROSE

### 8.4 Impairment profiles

The dataset ships no description of the profile ids (folder name `<date>_<app>_f1_..._f7`). Script
`12_decode_profiles.py` splits them into seven integer fields and correlates each field with what can
be measured per call:

{{profiles}}

Inferred meanings, from that evidence and **not documented by the dataset**:
- **f1 and f2:** throughput-like (kbps). They correlate with measured UDP byte rate (rho +0.63, +0.57)
  and with median fps (+0.77, +0.71); f1 is probably the mean and f2 its spread.
- **f3 and f4:** latency/jitter-like (0-1038 and 0-909, probably ms). They have weak positive
  correlation with onset count (+0.19, +0.23) and none with throughput.
- **f5:** loss-like (0-6, zero in 89% of calls).
- **f6:** unknown (21-58, rho +0.32 with call length).
- **f7:** a profile index (300 distinct values, 1-300).

Results split by profile group (random forest, h = 1, per-call results from the in-app condition of
section 8.3, whose folds differ from section 7):

{{impsplit}}

IMPSPLIT_PROSE

### 8.5 Webex: onsets from frame height and bitrate instead of fps

Script `13_alt_labels.py` reads `frameHeight` and `[bytesReceived_in_bits/s]` from the same inbound video
track the fps parser uses, and applies the same onset rule (drop >= 40%, 2 samples, first 10 s
skipped; minimum baseline 90 px or 50 kbps).

{{altlabels}}

Webex does not revive. Frame height gives 1 onset and bitrate 11 onsets in 8 of 280 calls, and none of
those 11 coincide with an fps onset. That is far below the 20 calls with an onset needed for
analysis. For contrast, Teams has 88 frame-height onsets (only 8 near an fps onset) and 192 bitrate
onsets, and Meet's bitrate onsets mostly coincide with its fps onsets (34 of 46). 20 Webex calls (23
overall) had no frame-rate series this script could read and were skipped. The main loader also
accepts other frame-rate stats, so its counts are slightly higher.

### 8.6 Preliminary warning-budget finding (external, not reproduced here)

Supplied by the author from a separate preliminary analysis of 24 Microsoft sample calls containing 7
capacity drops. The data and code are **not** in this repository, so the numbers cannot be checked
here. After a capacity drop, the median delay was 0.18 s to a queuing-delay rise, 0.42 s to a
receive-rate drop and 0.60 s to a video-quality drop. If this holds, network-visible signs lead the
quality drop by only a few tenths of a second. That fits the 1-3 s traffic-before-fps lags in section
7.4 and the steep loss of recall from h = 1 to h = 5.

## 9. What traffic looks like before an onset (precursor plots)

Figures: `results/precursors_meet.png` (23 event windows, 90 control windows) and
`results/precursors_teams.png` (45 and 220). Values are relative to each window's first-5-second
median. Controls are drawn from **all** calls of the app (not only calls with an onset). Each is
matched to an event window on time since call start (end within +-2 s), contains only valid seconds,
and has no onset from 10 s before to 10 s after its end. Meet's controls come from 69 calls (68 of them
without any onset), Teams' from 150 (139 without an onset). Event windows now use the recovery mask,
which is why Teams has 45 rather than 46.

- **Meet:** flat until about 5 s before onset, then packet rate and byte rate fall (to 0.76 and 0.65
  of the window start in the last second) and mean inter-arrival time rises (to 1.32x). Over the same
  seconds the time-matched controls sit at 1.09-1.19 for both rates and 0.96-1.00 for inter-arrival.
  A one-second bump at -5 s (bytes 1.26) is probably a few calls and is not interpreted.
- **Teams:** byte rate slides gradually from about 7 s before onset (0.94) to 0.69, and packet rate
  from about 5 s before (0.93) to 0.76. The controls stay between 0.99 and 1.38 (bytes, with a bump
  at -6 to -4) and 1.00-1.09 (packets). Inter-arrival is heavy-tailed (event means up to 1.94) and is
  not relied on.
- **Caveats:** the last 1-2 s of the drop may be the degradation itself or receive-side delay (section
  7.4). The controls drift slightly upward (rates still ramping mid-call), so compare event curves with
  the control curve, not with 1.0. Windows from one call are not independent.

## 10. Corrections to earlier reports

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
- **Features were never downlink-only.** Earlier text described "downlink" (and "uplink") features. Because
  the captures' IP addresses are hashed, every UDP packet was counted as downlink and the uplink features
  were all zero (section 6). The wording is corrected throughout; the numbers are unchanged and are now
  described as both directions combined.
- The precursor controls used to come only from calls that contain an onset (9 Meet control windows).
  They are now drawn from all calls and matched on time since call start (section 9).

## 11. Limitations and open items

- Small samples: 60 and 69 onsets; CIs are wide and several method differences are not resolvable.
- One dataset, in-lab, emulated impairments, three apps of which two are analysable.
- **Direction:** features mix both directions (section 6); a downlink-only rerun is the most important
  open item, because it may change the packet-count and inter-arrival results (Meet most).
- **Profile meanings are inferred**, not documented (section 8.4).
- Not yet done: repo restructure and `config.yaml`; `StratifiedGroupKFold` with an inner 20% validation
  split (rotating folds used instead, reason in section 6); the RTP-versus-IP/UDP comparison under the
  new evaluation.
- Open decision: onsets that begin while the previous episode is still recovering (13 of the 60 Meet
  onsets and 8 of the 69 Teams onsets) are kept as separate onsets. Dropping them changes h = 1 results
  only within noise (section 7.5); merging them into the preceding episode would change the onset
  definition and was not done.
- The additional experiments (section 8) use one fold seed and, for the drop-tail check, one repeat.
- The label-shift check shows the timing effect but cannot say which alignment is correct.

## 12. Reproducing

```
python -m unittest discover -s tests -v
python 05_cv_eval.py --manifest manifest.csv --app meet  --dataset in_lab --label-shift 0 --repeats 2 --boot 1000 --out results/ --cache <cache>
python 05_cv_eval.py --manifest manifest.csv --app teams --dataset in_lab --label-shift 0 --repeats 2 --boot 1000 --out results/ --cache <cache>
(repeat with --label-shift 1 and 2)
python 05_cv_eval.py ... --drop-tail-onsets --repeats 1          (section 7.5, meet and teams)
python 08_lag_table.py --manifest manifest.csv --cache <cache>   (and --max-lag 10 --name lag_table_pm10.csv)
python 04_precursors.py --manifest manifest.csv --app meet --dataset in_lab --out results --cache <cache>   (and teams)
python 09_feature_importance.py --manifest manifest.csv --cache <cache>
python 10_estimator_baseline.py --manifest manifest.csv --cache <cache> --app meet   (and teams)
python 11_transfer.py --manifest manifest.csv --cache <cache>
python 12_decode_profiles.py --manifest manifest.csv --cache <cache>
python 13_alt_labels.py --manifest manifest.csv
python 14_traffic_rule_diag.py --manifest manifest.csv --cache <cache>
python 06_make_tables.py results
python 07_build_report.py
```

Each run writes `results/cv_<tag>_meta.json` (arguments, seeds, constants, library versions, git
commit or `no-commit`). Seeds: folds and random scores `2000 + repeat`, bootstrap `12345`.
