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

{{onsetaudit}}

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

{{audit}}

## 4. Why the real-world data is out of scope

{{duration}}

No real-world call reaches 30 s, but the onset definition needs 10 s of startup plus a 10 s baseline
before it can fire. The clips are also not parts of a longer call: for 0 of the roughly 2,900
consecutive clip pairs within a client folder does the next clip start within 5 s of the previous one
ending; the median gap is about 30 min (Webex) to 1.5-2 h (Meet, Teams). (Durations come from the
original labels; the conclusion does not depend on the label fixes.)

## 5. Event-definition sweep (current labels, shift 1, in-lab)

{{sweep}}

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

{{dircheck}}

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

{{calib}}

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

{{multidraw}}

h = 3:

{{multidraw_h3}}

h = 5:

{{multidraw_h5}}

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

{{section:meet, label shift 1 s (calibrated alignment, primary)}}

Draw 0 is the highest of the five draws for random forest (0.50 against a mean of 0.45); its CIs are for this
draw only. Operating curves: `results/cv_in_lab_meet_shift1_curves.png`.

### 7.3 Teams: detailed tables for fold draw 0

{{section:teams, label shift 1 s (calibrated alignment, primary)}}

Every method needs 39-106 false alarms/hour at its F1-optimal threshold in this draw (five-draw means 42-96).

### 7.4 Webex: detailed tables for fold draw 0

{{section:webex, label shift 1 s (calibrated alignment, primary)}}

With 27 onsets the CIs are wide. The traffic rule recalls nothing at 20 false alarms/hour: all 40 of its largest
byte-rate drops are in calls without an onset (section 7.9).

### 7.5 Warning budget: lead time against random alarms at the same alarm count

For each method and threshold rule, the share of *all* onsets warned at least x seconds ahead (h = 1 model),
as mean (range across five draws) [95% CI of the mean], with random scores fired at the same number of alarms
in each test fold in parentheses (five-draw mean). Computed by `21_multi_draw.py` on the same runs as section 7.1.

F1-optimal threshold (`valF1`):

{{multidraw_leads}}

20 false alarms/hour validation budget (`fa20`; realised rates in the table):

{{multidraw_leads_fa20}}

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
{{md_impsplit}}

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

{{md_variants}}

- **Downlink beats uplink** for every app and model. At h = 1, random forest averages 0.45 with downlink and 0.22
  with uplink on Meet (CIs 0.35-0.54 and 0.16-0.28 do not overlap), 0.32 and 0.14 on Webex, 0.32 and 0.24 on
  Teams; recall at 20 false alarms/hour falls from 0.49 to 0.19 on Meet and from 0.60 to 0.19 on Webex.
- **Both directions add nothing reliable.** h = 1 F1 with "both" is within -0.01 to +0.03 of downlink for every
  method and app (five-draw means), with overlapping CIs.

Draw-0 tables with per-draw CIs:

{{variants}}

### 7.8 Sensitivity to label alignment and to recovery-tail onsets (downlink)

Mean across five fold draws (range) [95% CI of the mean], valF1 threshold:

{{md_shifts}}

The calibrated shift is 1. At h = 1, random forest F1 at shifts 0 / 1 / 2 averages 0.54 / 0.45 / 0.36 for Meet,
0.36 / 0.32 / 0.30 for Teams and 0.32 / 0.32 / 0.31 for Webex; Meet's recall at 20 false alarms/hour goes 0.68 /
0.49 / 0.38. One second of misalignment therefore moves Meet's h = 1 result by about 0.09 F1 in either direction,
and Meet's apparent early warning at shift 0 is partly label timing. The effect fades with the horizon (Meet
random forest at h = 5: 0.21 / 0.23 / 0.20) and is small or absent for Teams and Webex. Onset counts fall slightly
as the shift grows (Meet 54 / 48 / 42), so the columns are not on identical onset sets.

*Correction:* an earlier version of this section, based on fold draw 0 alone (Meet 0.52 / 0.50 / 0.34), said the
step from shift 0 to 1 had become small. That draw is the best of the five at shift 1; over five draws the step is
0.09. Draw-0 tables for every shift remain below for reference.

{{shiftsens}}

Onsets that begin inside the previous episode's recovery tail (10 Meet, 16 Teams, 0 Webex at shift 1) are kept
in the primary analysis. Dropping them (and masking the 10 s before each):

{{droptail}}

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

{{lag}}

Over +-10 s:

{{lag10}}

- **Teams:** 150 of 288 calls sit exactly at -1; 72 have the fps changing 4 s or more *before* the downlink bytes.
- **Meet:** 172 of 299 calls sit at -1 or -2, with tails both ways.
- **Webex:** 117 of 280 at -1, but 69 at -3 to -5.
- Whole-call correlation picks one lag per call; it does not show that the lag holds at each onset.

**Why the traffic rule recalls nothing at low false-alarm rates.** Ties are not the cause: scores near the top
are distinct, and only 1 (Meet), 11 (Teams) and 9 (Webex) valid seconds score exactly 1
(`14_traffic_rule_diag.py`).

{{tcdiag}}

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

{{md_estimator}}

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

{{featimp}}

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

{{md_transfer}}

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

{{profiles}}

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

{{altlabels}}

Webex's onsets come from the frame-rate labels, not from resolution or bitrate: it has 1 frame-height onset
and 11 bitrate onsets (1 within 3 s of an fps onset), against 30 frame-rate onsets. Meet's bitrate onsets
overlap its fps onsets most (35 of 45 within 3 s). 23 calls (20 of them Webex) have no `framesPerSecond`
series and are skipped by this script.

### 8.6 Preliminary warning-budget finding (external, not reproduced here)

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
