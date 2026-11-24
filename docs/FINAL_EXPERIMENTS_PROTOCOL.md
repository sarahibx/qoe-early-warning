# Final-report experiments: analysis plans

Each section is written and committed **before** the analysis it describes is run; the commit that adds a section is
its time stamp. Anything decided after a result was seen is marked *post hoc*. Unless stated otherwise every analysis
uses the evaluation of `v2/PROTOCOL_V2.md`: RTP-eligible calls, received-frame label with shift +1, onset rule, credit
window s + h + 1 <= t <= s + 11, 5 s cooldown, one-to-one matching, delivered warning t - s - 1 - 0.083 s, grouped
5-fold cross-validation over impairment profiles with fold draws 2000-2004, thresholds from validation calls only.
Primary setting: random forest (200 trees, min 5 samples per leaf, balanced-subsample class weights, random_state 0),
IP/UDP features, h = 1 s, 10 FA/h, endpoint = share of onsets warned >= 3 s.

## Batch 1 (written 2026-11-17, before any Batch 1 analysis was run)

### Fact checked before planning

Within each application every in-lab impairment profile (the seven-parameter folder id) is used by exactly one call:
Meet 300 profiles / 300 calls, Teams 293 / 293, Webex 300 / 300. The same profiles are reused across applications
(293 profiles occur in all three). Within an application a bootstrap that resamples profiles is therefore the
call-level bootstrap. The reviewer's concern (correlated calls) can still apply to calls with *similar* conditions or
recorded close in time, so T1 adds two coarser cluster definitions as stricter checks.

### T1. Cluster bootstrap

- **Measured.** For every number in Tables 1-2 of progress report 3, H1 and the transfer results: the 95% percentile
  interval of (i) the reported call-level bootstrap (B = 1000), (ii) a profile-level cluster bootstrap, B = 2000,
  seed 12345, all calls of a drawn profile kept together; and two stricter cluster bootstraps, B = 2000:
  (iii) *similar-throughput clusters*: within each application, calls ordered by the profile's throughput parameter
  (f1, ties by profile id) and cut into 30 equal-count blocks (about 10 calls each); (iv) *recording-order clusters*:
  calls ordered by recording timestamp (the Unix time in the capture file name) and cut into 30 consecutive blocks.
- **Paired.** The same resampled clusters for every method, setting and fold draw; a five-draw mean is computed per
  resample, as in the main grid. Transfer: clusters of the target application's calls.
- **Decision.** Each conclusion is "unchanged" if its CI decision (interval above 0 / includes 0 / below 0) is the same
  as reported, else "changed". A change under (ii) is a change of the result; changes under (iii)-(iv) are reported
  as sensitivity to the cluster definition.

### T2. Operating curve

- **Measured.** Share of onsets warned >= 3 s and the false-alarm rate reached on test calls, for random forest
  IP/UDP, random forest IP/UDP + RTP, traffic-change rule and random alarms, Meet and Teams, h in {1, 3, 5}, at
  validation budgets b in {1, 2, 5, 10, 20} FA/h. Threshold per fold: the protocol's budget rule (largest validation
  recall with validation FA/h <= b; ties to the lower FA/h; protocol candidate grid; if no candidate meets b, the
  highest candidate). Five-draw mean, profile-level CI (B = 2000).
- **Comparisons.** Model - random and model - traffic rule at every budget (paired). Descriptive: no new hypothesis,
  no multiplicity claim. The 10 FA/h point must reproduce the main grid exactly (pipeline check).
- **Stated in advance.** A validation fold holds only a few monitored hours, so a 1-2 FA/h budget allows a handful of
  validation false alarms; the realised test FA/h is reported beside every share.

### T3. Negative controls

- **(a) Shuffled labels.** In every training fold the list of onset times is permuted across the training calls
  (seed 3000 + 10 x draw + fold); each training call receives another call's onsets (onsets beyond its length are
  dropped), targets are rebuilt with the protocol's target rule, training rows are the call's usual labelled rows.
  Same random forest, IP/UDP, h = 1. Validation (threshold) and test use the true labels. Five draws.
- **(b) Time-shifted labels.** The unchanged main-grid model and its fa10 thresholds; on test calls every onset and
  its episode are moved +30 s; onsets that leave the call are dropped. Random alarms are scored against the same
  shifted onsets as the matching chance level. Secondary (because a +30 s shift removes onsets in short calls):
  circular shift by +30 s within the monitored part of the call, which keeps every onset.
- **Pass criterion.** A control passes if its share warned >= 3 s is not above the random-alarm level: its point
  estimate lies within the random-alarm 95% CI, or the paired difference control - random has a CI that includes 0.
  Reported with the paired difference control - model.
- **Amendment (post hoc, 2026-11-17, after the first T3 run).** Every Meet call that contains an onset is 37-38 s
  long, so the +30 s shift drops all 45 Meet onsets, and the circular +30 s shift within the 27-28 s monitored part
  moves Meet onsets by a median of only 2 s (still inside the 11 s credit window): neither version of (b) is a valid
  control for Meet. Teams calls are 44-70 s (median circular displacement 18 s). Added, run after this note:
  (b2) *test-time onset permutation*: the unchanged model and thresholds; in each test fold the onset lists (with
  their episodes) are permuted across the test calls with at least one onset that have the same length (seed
  6000 + draw); a call keeps its own onsets only if no other call of its length exists. (b3) circular shift by half
  the monitored length. Both for Meet and Teams; same pass criterion.

## Batch 2 (written 2026-11-17, before any Batch 2 analysis was run)

Both analyses use Meet and Teams (Webex: descriptive rule), label shift +1, the onsets of the main grid, and the
profile-level bootstrap (B = 2000, seed 12345; one profile = one call, so onsets of a call are resampled together).

### T4. Warning relative to the decline start

- **Decline start.** For an onset at t with baseline b (the baseline in force at t), walk back from t - 1 while the
  received frame rate is below 0.9 b. The decline start d is the earliest second of this run (d = t if fps(t - 1)
  >= 0.9 b). The walk stops at a second without a label, at the 10 s startup, and at a second inside an earlier
  episode; an onset whose run reaches one of these is flagged as censored. D = t - d is the visible deterioration
  before the onset.
- **Re-scoring.** Main model (random forest, IP/UDP, h = 1, fa10, five draws), the same credited alarms as the main
  grid (credit rule relative to the onset, unchanged). For a credited alarm on row s: warning before the decline start
  = d - s - 1 - 0.083 s. Reported: share of all onsets warned >= 0, >= 1 and >= 3 s before the decline start, beside
  the share warned >= 3 s before the onset; the same for the IP/UDP + RTP model and the traffic rule; distribution of
  D (counts per value, median, share D >= 1, share D >= 3, censored count).
- **Reading.** The difference between "warned >= 3 s before onset" and "warned >= 3 s before decline start" is the
  part of the reported warning that arrives after the frame rate has started to fall.

### T5. Per-onset precedence test (H1 strengthening)

- **Normal range.** Per call, the H1 control rows (after startup, labelled, >= 5 s from every episode second;
  >= 5 rows needed). For each series x in {byte rate, inter-arrival std, received fps}: a row is *out of range* if
  x < 5th or x > 95th percentile of the call's control rows (the same two-sided rule for all three series).
- **Departure.** k_x = number of consecutive out-of-range rows immediately before the onset (rows t - 1, t - 2, ...,
  at most 10); a row before the startup, inside an earlier episode, or (for fps) without a label ends the run. The
  sustained departure time is t - k_x. Lead of feature f = k_f - k_fps (positive: traffic left its normal range first
  and stayed out until the onset).
- **Statistics per application and feature (bytes, iat_std; "either" = max(k_bytes, k_iat) as secondary):** mean and
  median lead with profile-level CIs; share of onsets with lead > 0 (traffic first), lead < 0 (frame rate first) and
  lead = 0.
- **Test.** Precedence is supported for an application and feature if the CI of P(lead > 0) - P(lead < 0) lies above
  0; it is contradicted if the CI lies below 0; otherwise not established. Primary features: bytes and iat_std (two
  tests per application, reported without correction and with Holm over the four).
- **Secondary.** First-exit version: the first out-of-range row in [t - 10, t - 1] (no persistence required); none
  -> t. The event-study figure is redrawn with profile-level bands (B = 2000).

## Batch 3 (written 2026-11-17, before any Batch 3 analysis was run)

Primary setting only (IP/UDP, h = 1, fa10, Meet and Teams, five fold draws, the main grid's folds), thresholds by the
protocol's budget rule on validation calls; paired differences against the random forest with profile-level CIs
(B = 2000). Webex is not run (descriptive rule).

### T6. Temporal baselines

- **(a) CUSUM change-point score (label-free, no training).** For x in {byte rate, inter-arrival std}, causal
  reference per row s: median m_s and robust scale r_s = 1.4826 x MAD of rows s - 20 .. s - 1 (at least 5 rows,
  r_s floored at 1e-9 and at 5% of |m_s|); standardised deviation in the degradation direction, z = (m_s - x_s) / r_s
  for the byte rate (a drop) and z = (x_s - m_s) / r_s for the inter-arrival std (a rise); z = 0 without enough
  history. One-sided CUSUM C_s = max(0, C_{s-1} + z_s - 0.5), no reset. Score = max(C_bytes, C_iat). Direction is set
  by the mechanism (congestion lowers delivered bytes and spreads packet arrivals), not by results.
- **(b) Sequence model (GRU).** Input: the 32 IP/UDP features of rows s - 10 .. s (11 rows; rows before the call
  start are zero after standardisation, with a 0/1 padding indicator), standardised with training-fold means and
  standard deviations. One GRU layer (hidden 32), last hidden state -> linear -> logit. Target and training rows as
  the random forest (same targets, labelled rows of training calls); class-weighted binary cross-entropy (positive
  weight = negatives / positives on the training rows). Adam, learning rate 1e-3, batch 256, at most 40 epochs, early
  stopping on the weighted loss of the validation calls (patience 5, best epoch restored); torch seed 0 per fold,
  CPU, single thread. No architecture or setting is changed after results are seen.
- **Reported.** Share warned >= 3 s, recall, FA/h reached; paired difference vs the random forest.
- **Reading.** If neither baseline beats the random forest (difference CI includes 0 or is below 0), the result is
  consistent with the limit lying in the signal rather than the model family, within the tested families.

### T7. Model-family robustness and fixed settings

- **Models.** Logistic regression and histogram gradient boosting as already run in the main grid with fixed
  settings (no tuning anywhere; no setting is changed in this batch). Settings recorded from the code.
- **Reported.** Primary endpoint per model and setting; per model: model - random, H2 (model - traffic rule) and H3
  (RTP - IP/UDP), profile-level CIs (B = 2000). A conclusion "does not depend on the model family" if all three
  models give the same CI decision.

## Batch 4 (written 2026-11-17, before any Batch 4 analysis was run)

### T8. Error analysis (random forest, IP/UDP, h = 1, fa10, Meet and Teams, all five draws)

- **Onset classes** per draw: *warned* (delivered warning >= 3 s), *late* (credited, < 3 s), *missed*. Each
  onset-draw pair has weight 1/5, so group shares are five-draw means.
- **Onset attributes:** depth = minimum fps over the episode / baseline; episode duration (s; flagged if the episode
  runs to the end of the call); baseline fps; pre-onset byte change = mean bytes of rows t - 3 .. t - 1 / median
  bytes of rows t - 13 .. t - 4, minus 1; pre-onset iat_std change = the same ratio for iat_std; impairment profile
  throughput mean (f1), throughput variability (f2 / f1), latency (f3).
- **Comparison:** mean (and median) of each attribute per class; difference warned - missed with a call-cluster
  bootstrap CI (B = 2000). Descriptive, no correction; a difference is called a difference only if its CI excludes 0.
- **False alarms** (each, per draw, weight 1/5): byte change and iat_std change around the alarm row s (rows s - 2 .. s
  vs median of rows s - 12 .. s - 3); context class: *near an onset* (an onset within s + 1 .. s + 15 that this alarm
  did not credit), *after an episode* (within 15 s after an episode ends), *call without onset*, *other*. Reference:
  all other monitored, labelled rows of the same calls (same two change measures), to show what distinguishes the
  rows that trigger false alarms.
- **Example timelines** (draw 0, Teams; chosen at random with seed 7, not by appearance): one warned onset, one
  missed onset, one false alarm. Panels: fps with baseline and onset, byte rate, iat_std, model score with the fa10
  threshold, alarms.

### T9. Stratification by impairment type

- **Check done before planning.** The vcaml paper generates in-lab conditions from M-Lab NDT speed-test traces
  (throughput drawn per second from a normal distribution with the trace's mean and variance; RTT and loss follow the
  trace; values held for 1 s). It gives no categorical impairment types (for example gradual vs abrupt). The
  per-call profile fields (throughput mean and spread, latency mean and spread, loss) are available, with meanings
  inferred from the data (`12_decode_profiles.py`) and consistent with that description.
- **Analysis.** The stratification already specified in `35_onset_predictability.py` (tertiles of throughput level,
  throughput variability, latency level, latency variability over the calls with an onset; per-onset five-draw
  warned share; call-level cluster bootstrap) rerun with B = 2000. Exploratory.

## Batch 5 (written 2026-11-17, before any Batch 5 analysis was run)

### T10. Labelled target calls needed for transfer

- Folds as in the transfer experiment (union of Meet and Teams profiles, seed 2000 + draw). For test fold k of the
  target, the source model of the transfer condition is reused. k_lab in {5, 10, 20, 40} target calls are drawn
  uniformly at random from the target calls outside test fold k (seed 5000 + 100 x draw + 10 x repeat + fold), 4
  repeats per fold draw (20 per k in total).
  - *recalibrate*: source model, fa10 threshold chosen on the k_lab labelled target calls (budget rule).
  - *augment*: random forest retrained on the source training calls plus the k_lab target calls; fa10 threshold on
    the same k_lab target calls.
- Reported: share warned >= 3 s on the target test calls and FA/h reached, mean over the 20 repeats, with the
  spread across repeats, beside transfer without target labels and in-app.

### T11. Second-dataset check of the observation limit

- Not run here: neither the MMSys 2024 challenge data nor the earlier 7-drop analysis is in this repository.

## Round 2 (written 2026-11-17, before any Round 2 analysis was run)

Same evaluation and profile-level bootstrap (B = 2000) as above unless stated.

### R1. Threshold grid at low budgets

- **Rule.** For budget b, first the protocol rule on the protocol grid (unchanged). Only if no protocol candidate meets
  b on the validation calls, the search continues over every distinct validation score above the 99th percentile, up
  to the maximum (largest validation recall with validation FA/h <= b, ties to the lower FA/h). If still no candidate
  meets b, the fold is **budget not reachable**: the method issues no alarm in that test fold (an operator who cannot
  meet the budget does not alarm), and the fold is counted and reported. Folds where the protocol grid met b keep their
  threshold, so every cell that was reachable before reproduces exactly (asserted for 10 and 20 FA/h).
- **Reported.** T2 table and figures at 1, 2, 5, 10, 20 FA/h for all four methods and h = 1, 3, 5: share warned >= 3 s,
  FA/h reached, folds with the budget not reachable, and the monitored validation hours per fold (a budget b cannot be
  resolved when one false alarm on the validation calls already exceeds b).
- **Secondary.** The same shares computed only over test folds whose budget was reachable (onsets of those folds).

### R3. Label-free threshold calibration for transfer

- **Setting.** Transfer folds and source models of the transfer experiment (union-profile folds, seed 2000 + draw;
  random forest trained on the source application's training calls; IP/UDP; h = 1).
- **Method.** Unlabelled target calls = target calls outside the test fold. Target alarm rate r = alarms per monitored
  hour that the source model's fa10 threshold produces on the source validation calls (label-free on the target).
  The threshold is the value at which the source model's alarms on the unlabelled target calls (alarm policy with
  cooldown, every second after the startup) come closest to r per monitored hour (ties to the higher threshold);
  found over the distinct scores of those calls. No target label is used.
- **Secondary.** Fixed target rate of 10 alarms per monitored hour.
- **Unlabelled calls.** n_u in {5, 10, 20, 40, all}; subsets drawn uniformly (seed 7000 + 100 x draw + 10 x repeat +
  fold), 4 repeats per fold draw (20 per n_u); "all" once per draw.
- **Comparisons (same target test calls).** Source threshold as is (transfer), T10 recalibration with 20 / 40
  labelled calls, in-application training. For n_u = all: share warned >= 3 s and FA/h reached, five-draw means with
  profile-level CIs, paired differences label-free - transfer and label-free - in-app. For subsets: mean and 10th-90th
  percentile over the 20 draws. The source-threshold condition must reproduce the transfer experiment exactly.

### R4. History length

- **Definition.** The only features reaching back 11 s are the four relative-level features (current value over the
  median of the previous 10 s, for packets, bytes, bursts and mean inter-arrival time); every other context window is
  <= 5 s. History H in {5, 11, 20} s: the relative-level features use the median of the previous H - 1 s (at least 3);
  for H = 20 the rolling mean and standard deviation over 20 s of the same four series are added (40 features). H = 11
  is the main grid (32 features; must reproduce exactly). The traffic-change rule is not changed.
- **Run.** Random forest, IP/UDP, h = 1, fa10, Meet and Teams, the main grid's folds and five draws, thresholds on
  validation. Reported: share warned >= 3 s, recall, FA/h, paired differences 5 - 11 and 20 - 11 s.

### R7. Event definition: baseline floor

- **Alternative definition.** The onset rule with the baseline floor lowered from 10 to 5 fps (everything else
  unchanged, including episodes and masks). Secondary: no floor.
- **Re-scoring only.** The stored main-grid scores and their fa10 thresholds (chosen on validation with the original
  labels) are re-scored against the alternative onsets: share warned >= 3 s, recall, FA/h, onsets added, and the number
  of former false alarms that now credit an onset. Random forest IP/UDP and RTP, traffic rule, random; Meet and Teams;
  profile-level CIs.
- **Statement.** The false-alarm rate is called inflated by the 10 fps floor if the FA/h under the alternative is lower
  with a paired CI excluding 0.

### R2. Observation limit on the MMSys 2024 emulated data (T11)

- **Data.** The public emulated dataset of the ACM MMSys 2024 bandwidth-estimation challenge (calls with ground-truth
  bottleneck capacity). The mapping of fields (capacity, receive rate, delay, video quality) and the step length is
  recorded from the data format before any statistic is computed.
- **Step drop.** A step at time t0 where the ground-truth capacity falls by >= 50% from the median of the previous 5 s
  to the median of the following 5 s, with the drop happening within one step and no other drop in the preceding 10 s.
- **Times.** From t0 to (i) delay rise: first step where the delay exceeds the pre-drop 5 s median by >= 50 ms;
  (ii) receive-rate fall: first step where the receive rate is below 70% of its pre-drop 5 s median; (iii) quality
  drop: first step where the video quality score falls below its pre-drop 5 s median by >= 0.5. Each searched within
  10 s; not reached = censored (reported).
- **Statistics.** Median time and call-level bootstrap CI (B = 2000; drops of a call resampled together), share
  reached within 1 s, counts.
- **Field mapping (recorded 2026-11-17 from the format of one public sample call, before any drop was analysed).**
  One step = 60 ms; per call `true_capacity` (bps), `video_quality` (0-5, missing values skipped),
  `observations` (150 values; slot 0 of each feature is the most recent 60 ms interval, checked by the shift pattern
  of the slots). Receive rate = observation 0 (bps); delay = observation 40 (ms). Because 60 ms values are noisy, each
  condition (i)-(iii) must hold for >= 3 consecutive steps (180 ms); the time is that of the first of them. **Noise
  floor (placebo):** the same detectors run from time points at least 10 s away from any capacity change (one per call
  where available, the first such point after 10 s); their times give the chance-trigger distribution against which
  the post-drop times are read.
- **Deviation (2026-11-17, before any drop was analysed): random sample of calls.** The emulated dataset is three zip
  archives of 9,405 calls (8 GB); the available link delivers about 0.05-0.11 MB/s, so the full download would take
  more than 20 hours. The analysis reads individual calls from the remote archives with HTTP range requests
  (`v2/remote_zip.py`) and uses a uniform random sample of 600 calls (members of the three archives sorted by archive
  and name, numpy seed 2024, without replacement). Everything else is as registered. The sample list is saved with the
  results so the same calls can be re-read.

## Round 3 (written 2026-11-18, before any Round 3 analysis was run)

Same calls (RTP-eligible set), folds (seed 2000 + draw), targets, alarm policy, scoring and fa10 validation rule as
the main grid; random forest with the fixed settings; h = 1; Meet and Teams; profile-level bootstrap (B = 2000, seed
12345); five-draw means. Inspection before this plan, without outcomes: every in-lab Meet and Teams call with a
readable label file has the statistics listed in S1 on the label track. qpSum, frameWidth and frameHeight start one
or more samples later than the frame counter (67 Meet calls, all Teams calls) with the same end time; they are aligned
on their last samples.

### S1. Receiver-statistics observer (privileged)

- **Statistics** (inbound video track of the label, webrtc-internals samples placed on the label grid by their real
  sample times as the label is; per-sample values averaged within a grid second):
  rates from cumulative counters (increment / real sample spacing): packetsReceived, packetsLost, bytesReceived
  (bit/s), framesDropped, keyFramesDecoded, nackCount, pliCount, firCount, freezeCount, totalFreezesDuration,
  pauseCount, totalPausesDuration; per-frame interval values: jitter-buffer delay per emitted frame,
  decode time, processing delay, inter-frame delay mean and standard deviation (per decoded frame), QP per decoded
  frame, bytes per received frame; current values: jitter, frameWidth, frameHeight. Counter decreases and undefined
  ratios (no frame in the interval) are missing.
- **Reporting delay 1 s**, exactly as the telemetry baseline: the series are shifted with the label (+1) and row s
  sees values up to s - 1 only. Context transforms of the IP/UDP features (rel10, m3, m5, std5, slope5) are applied to
  bit rate, packets lost, jitter-buffer delay and bytes per frame; missing values become 0, as for the traffic
  features.
- **Models.** (A, primary) receiver statistics alone, with no frame-counter series (framesReceived, framesDecoded,
  framesPerSecond); (B) receiver statistics + the 32 IP/UDP features; (C, secondary) receiver statistics + the
  telemetry baseline's frame-rate-history inputs (the full privileged receiver).
- **Endpoint.** Share of onsets warned >= 3 s at the fa10 validation threshold, with recall and FA/h; paired
  differences A - IP/UDP model, B - IP/UDP model, B - A, C - telemetry baseline (frame-rate history only), on the same
  test calls.

### S2. Application adaptation around onsets (Meet vs Teams)

- **Signals** (receiver view of the remote sender, label grid, shifted with the label): received bit rate, frame
  height, bytes per received frame, QP per decoded frame, received frame rate (the label).
- **Windows.** Every onset of the RTP-eligible calls, seconds -15 to +10 around the onset second (truncated at call
  edges). Reference = median over -15 to -6 (>= 5 values present, else the onset is skipped for that signal).
- **Figure.** Median of signal / reference per second with profile-level bootstrap CI bands, per application.
- **Registered tests (per onset; shares with profile-level CIs, difference Meet - Teams):**
  (a) resolution lowered before the onset: the minimum frame height over -5 to -1 is below the reference;
  (b) bit rate lowered before the onset: the mean bit rate over -3 to -1 is <= 70% of the reference;
  (c) resolution held through the onset: the frame height over 0 to +2 never falls below the reference (onsets with
  these seconds present). Hypotheses: (a) and (b) more frequent in Meet; (c) more frequent in Teams.
- Secondary: (a)-(c) split by the T4 abrupt / gradual classification; median time of the first frame-height drop
  relative to the onset.

### S3. Label-free calibration within an application

- **Setting.** Score store of the primary setting (random forest, IP/UDP, h = 1): same models, validation and test
  scores. The labelled fa10 threshold is replaced by a threshold set on the validation calls without their labels:
  the value whose alarm rate per monitored hour on those calls is closest to the target rate (rate matching of R3).
- **Target rates.** (i) 10 alarms per monitored hour; (ii) the training-set alarm rate: alarms per monitored hour on
  the training calls at the threshold that meets 10 FA/h on the training calls, computed from out-of-bag scores of
  the same random forest (refitted with out-of-bag estimation; its validation and test scores must equal the stored
  ones, asserted). Secondary (iii): that out-of-bag training threshold used directly, with no validation calls.
- **Unlabelled calls.** All validation calls, and subsets n_u in {5, 10, 20, 40} drawn with the R3 seeds (7000 + 100 x
  draw + 10 x repeat + fold, 4 repeats).
- **Comparison.** Share >= 3 s and FA/h reached on the test calls; paired differences against the labelled fa10
  threshold.

### S4. Paper support package

- Methods appendix (plain text): onset rule, scoring rule, features with formulas, model settings, bootstrap.
- Main results table in LaTeX, written by a script in `reproduce_final.sh` from the result CSVs (no hand-copied
  numbers).
- Release checklist: licence, data-download script instead of shipped data, local paths and usernames removed from
  every tracked file, README for running everything.

## Round 4 (written 2026-11-18, before any Round 4 analysis was run)

Same ground rules as Round 3: RTP-eligible calls, score-store folds (seed 2000 + draw), targets, alarm policy,
scoring, fa10 validation rule, random forest with fixed settings, h = 1, Meet and Teams, profile-level bootstrap
(B = 2000, seed 12345), five-draw means, primary endpoint = share of onsets warned >= 3 s.

### U1. Operator-realistic visibility

- **Views** (downlink direction from the full capture, as an operator classifies flows by header; labels, masks and
  onsets unchanged):
  (a) random packet sampling 1 in 10 and 1 in 100: every packet kept independently with probability 1/N (numpy
  generator seeded with 4000 + N and the CRC-32 of the call id); the 32 IP/UDP features recomputed on the kept
  packets, counts not rescaled;
  (b) per-flow counters: packets and bytes per second only. Inputs: pkts, bytes, bytes / pkts, silent, and rel10,
  m3, m5, std5, slope5 of pkts and bytes (14 features; no per-packet sizes or timing);
  (c) timestamps truncated to 1 ms and to 10 ms (floor), the 32 features recomputed.
- The full view rebuilt by the same code must equal the cached features (asserted).
- **Endpoint.** Share >= 3 s, recall and FA/h per view; paired difference view - full visibility (score store).

### U2. Equivalence test for RTP

- **Quantity.** H3 = share >= 3 s (RTP setting) - share >= 3 s (IP/UDP setting), random forest, fa10, h = 1, paired
  profile-level bootstrap of the five-draw mean (score stores), Meet and Teams.
- **Margin** 5 percentage points. TOST at alpha = 0.05 per side: equivalence when the 90% percentile interval lies
  inside (-5, +5) points.
- **Detectable gain:** (z_0.975 + z_0.80) x bootstrap SD of H3, the smallest true RTP gain the two-sided 5% test of
  H3 detects with 80% power under a normal sampling distribution.

### U3. What an operator would see (primary operating point)

- **Episode** of an onset = the seconds from the onset until the frame rate exceeds 0.8 x the onset baseline (the
  scored-second mask's episode); length L in seconds (truncated at the call end, flagged); depth = 1 - (minimum
  fps in the episode) / baseline.
- (a) share of degraded seconds (sum of L) that belong to episodes warned >= 3 s ahead;
- (b) share >= 3 s for the longest third and for the deepest third of onsets (onsets at or above the 2/3 quantile of
  L, of depth, within the application);
- (c) cumulative share of onsets warned with a delivered warning >= x s, x = 0..10, model and random alarms (fig8);
- (d) precision = warned / (warned + false alarms).
- Five-draw means with profile-level CIs.

### U4. Shift within an application

- **Throughput tertiles.** Calls split by the tertiles of their profile's mean throughput (f1) within the
  application. For each held-out tertile: test = its calls; the profiles of the other two tertiles are split into
  five folds by the main-grid fold rule (seed 2000 + draw); fold 0 = validation (fa10 threshold), folds 1-4 =
  training. Comparison: the standard in-application result on the same test calls (score store), paired.
- **Pooled Meet + Teams model:** already run in the transfer experiment (union-profile folds; trained and validated on
  both applications, tested on each). Its stored per-call results are reported here with profile-level CIs and
  paired against the in-application condition of the same folds.

### U5. Processing cost

- One process, every numerical library limited to one thread, random forest inference with n_jobs = 1.
- (i) Streaming: for each second, the features of that row computed from the last 12 s of packets, then one
  prediction (method of 25_processing_time.py); 20 calls per application.
- (ii) Batched: features of whole calls, then one prediction call over all rows; cost per call-second.
- Reported: median and 99th percentile ms per call-second, concurrent calls per core = 1000 ms / per-call-second
  cost (median and p99), and the hardware line. Packet capture and parsing are not included.

### U6. Real-world captures: feasibility only

- Count captures, their lengths, and whether a 1 s scoring window and the onset rule are computable; no model is run
  until the team decides.

### U6b. Alarm rate on real-world captures (written 2026-11-18 after the feasibility report, before any model was run)

- **Question.** How often the alarms fire on real networks, as a check that the model does not fire constantly on
  real traffic. Descriptive: the captures are too short for the onset rule, so alarms are **not** classified as
  false or true, and no onset is scored.
- **Captures.** Real-world Meet and Teams captures with a video frame-rate label (540 and 399). The label grid gives
  only the row alignment and length. IP/UDP features are computed by the in-lab pipeline code.
- **Models and thresholds.** For each fold draw (0-4) and fold (0-4) of the score store: the fold's random forest
  (refitted on its training calls; its stored validation and test scores must be reproduced, asserted) and its fa10
  threshold (h = 1). That gives 25 models per application, each scoring every capture of its application.
- **Quantity.** Alarms per monitored hour (alarm policy unchanged: seconds >= 10, 5 s cooldown), and the share of
  captures with at least one alarm; mean over the 25 models. 95% CI: cluster bootstrap over the archive's capture
  folders (B = 2000, seed 12345).
- **In-lab reference at the same thresholds:** alarms per monitored hour on the in-lab test calls (i) over the full
  calls and (ii) over their first N seconds, N = the real-world median label length of the application (Meet 18,
  Teams 23); profile-level CI.

## Round 6 (written 2026-11-20; each plan before its task is run)

Same calls, onset rule, scoring rule (s + h + 1 <= t <= s + 11), 5 s cooldown, one-to-one matching, five fold draws
(seed 2000 + draw) and profile-level 95% CIs (B = 2000, seed 12345) as the main grid unless stated. Thresholds and
any tuning use training or validation calls only. Each task is reported under its own heading with a one-line verdict
("worked", "partly", "did not work") and the reason. Round 5 (V1-V4) was not run; references to it in the task list
are noted where they apply.

### W6. Search for an existing public dataset (time box 4 h; registered before searching)

- **Target.** Real-network video calls with packet traces and per-second video-quality labels.
- **Sources, in order.** Dataset and artifact sections of IMC, PAM, MMSys (Open Dataset and Software track), NOSSDAV,
  CoNEXT and SIGCOMM workshops, 2019 onwards; Zenodo, Figshare, GitHub, IEEE DataPort (queries "WebRTC QoE dataset
  pcap", "video conferencing traffic dataset frame rate", "Zoom Teams Meet packet trace QoE"); papers citing Sharma et
  al. (IMC 2023) and the MMSys 2024 bandwidth-estimation challenge.
- **Criteria.** (a) per-packet data or pcap, not only flow summaries; (b) per-second or finer video labels (frame rate,
  freezes or a quality score); (c) real networks, not only emulation; (d) calls >= 2 min; (e) a licence that allows
  research use and publication.
- **Verification.** For each candidate meeting (a)-(c) on paper, a small sample is downloaded (or the release listing
  inspected) to confirm that the fields exist.
- **Verdict.** "Use <dataset>" if one meets (a)-(e) with verified fields; "partly" if one meets (a)-(c) but fails (d) or
  (e); otherwise "nothing suitable found". The vcaml real-world captures (U6) are listed as the known reference.

### W1. Thresholds with a guaranteed false-alarm rate (registered before running)

- **Setting.** Random forest, IP/UDP, h = 1; Meet and Teams; budgets b = 2, 5, 10 FA/h. In-application: score store,
  25 fold-draw combinations per application; calibration calls = the fold's validation calls (training unchanged).
  Transfer: folds, source models and unlabelled target pool of R3 (target calls outside the test fold).
- **Loss per call.** Labelled: L_i(λ) = min(FA_i(λ) / hours_i, B) / B with FA_i the call's false alarms (score_call),
  hours_i its unmasked monitored hours (the FA/h denominator; calls with hours_i = 0 are left out) and B = 60 FA/h.
  Label-free: the same with A_i(λ) = all alarms and hours_i = monitored hours (seconds >= 10; no label used). This
  bounds false alarms per monitored hour. The standard FA/h divides by unmasked hours, so it is reported as realised,
  not as guaranteed. Target α = b / B (1/30, 1/12, 1/6). B and α are fixed here.
- **Guarantee.** The expected per-call rate (capped at B) on a new exchangeable call, not the pooled rate. Both are
  reported. Calls are the exchangeable unit.
- **Candidates.** All distinct monitored scores of the calibration calls, plus +∞ (no alarm). A loss is a step
  function of λ that changes only at these values.
- **Monotonicity check (decides the method, per version).** Over every calibration call of every fold and draw, count
  how often FA_i (or A_i) increases between neighbouring candidates. Never: conformal risk control (CRC), λ̂ = the
  smallest candidate with (n / (n + 1)) mean_i L_i(λ) + 1 / (n + 1) <= α. Ever: Learn-then-Test (LTT) with
  fixed-sequence testing from +∞ downwards, Hoeffding-Bentkus p-values for H0: E L(λ) > α, δ = 0.1, λ̂ = the last
  candidate rejected before the first non-rejection. CRC gives E[L] <= α; LTT gives P(E[L] <= α) >= 1 − δ. The method
  used is recorded. No feasible candidate other than +∞ means no alarm in that test fold (counted).
- **Comparisons.** In-application, per b: current threshold (R1 rule: protocol grid, else extended grid, else no
  alarm), guaranteed-labelled, guaranteed-label-free (validation calls without labels). Transfer, per b: source
  threshold (R1 rule on the source validation calls), guaranteed-label-free on all unlabelled target calls; R3's
  rate-matched threshold at b = 10 as a reference.
- **Reported per version, application and b:** (a) realised test FA/h, pooled and per-call mean (capped at B), five-draw
  means with profile-level CIs; (b) share of the 25 fold-draw combinations whose pooled test FA/h is <= b (and the
  same for the per-call mean); (c) share warned >= 3 s, paired difference against the current threshold; folds with no
  feasible threshold.
- **Sample size (transfer, label-free).** n_u = 5, 10, 20, 40 unlabelled calls, 20 subsets each (R3 seeds: 7000 +
  100 x draw + 10 x repeat + fold, repeats 0-3): share of fold-subset combinations with pooled test FA/h <= b, share
  with no feasible threshold, mean share warned >= 3 s. The conservatism at small n is expected and is reported as is.
- **Figure.** Realised against target rate per application: current, guaranteed-labelled, guaranteed-label-free
  (in-application); pooled rate filled, per-call mean open.
- **Verdict rule.** For each application and b, the guaranteed-labelled threshold "keeps the budget more reliably" if
  its per-call mean test rate is <= b (point estimate) and its share of fold-draws within budget (pooled) is >= the
  current threshold's. Worked: all six cells, with a warned-share cost at b = 10 of at most 5 points in both
  applications. Partly: some cells, or all cells at a larger cost. Did not work: no cell.

### W3. A queue model of the one-second lead (registered before opening the data that tests it)

- **Model and predictions:** `docs/W3_LEAD_MODEL.md` (committed with this plan). Slack S = 100, 200, 400 ms, fixed.
- **Prediction 1 (MMSys, R2 drops).** Drops with both a delay rise and a quality drop observed (not censored); lead =
  quality-drop time − delay-rise time; ρ = cap_after / cap_before. Spearman correlation of ρ and lead, 95% CI by
  call-level bootstrap (B = 2000, seed 12345; drops of a call together). Supported: CI above 0. Not supported: CI
  includes 0 or lies below 0. Censored drops are counted.
- **Prediction 4 (MMSys).** Queue term (S − 0.05 s) ρ / (1 − ρ) per drop for each S; median over drops, compared with
  the measured median lead. Supported: for at least one S the predicted median is within a factor of 3 of the
  measured median. Secondary: the same with the pre-drop receive rate as R, (S − 0.05)·C2 / (R − C2) for R > C2;
  the model's predicted delay-rise time t_det = 0.05 ρ / (1 − ρ) against the measured one (descriptive).
- **Prediction 2 (vcaml, RTP-eligible calls).** T5 method with x = jitter-buffer delay per emitted frame (S1 series,
  shifted with the label) against the received frame rate: normal range = the call's 5th-95th percentile over the
  T5 control rows; k_x = consecutive out-of-range rows before the onset (at most 10; a row before the startup, inside
  an earlier episode, or without a value ends the run); lead = k_jb − k_fps. Supported per application: CI of
  P(lead > 0) − P(lead < 0) above 0 (profile-level). Event-study curves (−15 to +10 s, median of x / reference, as S2)
  as a figure. Verdict: supported if in both applications, partly if in one.
- **Prediction 3 (vcaml).** Mean jitter-buffer delay over seconds −5 to −1 before each onset (>= 3 values), warned
  (>= 3 s, primary model, fa10) against missed onsets: per draw, mean(warned) − mean(missed); five-draw mean,
  profile-level CI. Supported per application: CI above 0. Secondary: the reference level (median over −15 to −6),
  which measures slack before the rise begins.
- **Verdict per prediction:** supported, not supported, or not testable (with the number behind it). The two
  datasets are reported separately: the MMSys quality score is not frame rate.

### W2. Adapting the model with unlabelled target traffic (registered before running)

Round 5 (V1-V3) was not run, so the "better of V1/V2" reference row is absent. Random forest, IP/UDP, h = 1.

- **Methods** (labelled source data plus unlabelled target rows only; target labels used only for evaluation):
  (1) *importance weighting*: logistic regression (C = 1, features standardised over source and target rows
  together) separates source training rows (the rows the forest trains on) from target adaptation rows (monitored
  seconds, no label used); w = p(target | x) / p(source | x) x n_source / n_target, clipped at min(99th percentile of
  w, 10); the forest is retrained with these sample weights. (2) *per-domain standardisation*: every feature is
  z-scored with the mean and SD of its own domain (source: monitored rows of the source training calls; target:
  monitored rows of the adaptation calls); the forest trains on standardised source rows; source validation calls use
  the source statistics. (3) *no adaptation* (reference).
- **Thresholds.** Primary: R3 rate matching (target rate = the model's alarm rate on the source validation calls at
  its fa10 threshold; matched on the unlabelled adaptation calls). Secondary: W1 label-free conformal threshold at
  10 FA/h on the adaptation calls. Each method gets its own source threshold and rate (its own model).
- **Settings.**
  (a) Cross-application, Meet -> Teams and Teams -> Meet: R3 folds and source splits; adaptation calls = target calls
  outside the test fold; evaluation = the target test fold. In-domain reference: in-application training on the
  same folds (transfer experiment, labelled fa10).
  (b) Throughput hold-out (U4): source split exactly as U4 (seed 2000 + draw). The held-out tertile's profiles are
  split into five folds by the main-grid fold rule (seed 3000 + draw); per fold k: evaluation = fold k calls,
  adaptation = the tertile's other calls. In-domain reference: the score store's in-application result on the
  same calls (labelled fa10). U4's own labelled-source fa10 threshold is shown as a further row.
  (c) Real-world captures (U6b): capture folders shuffled (seed 6000) and split into halves; adaptation = first half,
  evaluation = second half. Source = the 25 score-store fold models' training calls (refitted). Alarm rate only
  (alarms per monitored hour on the evaluation half, at the source fa10 threshold of each method), cluster bootstrap
  over folders; no onset is scored.
- **Diagnostics (reported before the results).** Domain-classifier AUC, out-of-fold over five call-grouped folds;
  effective sample size of the clipped weights, (Σw)² / Σw², as a share of the source training rows; share of
  weights clipped.
- **Reported.** Per setting and method: share warned >= 3 s and FA/h (five-draw means, profile-level CIs), paired
  differences against no adaptation and against in-domain training; for (c) alarm rate per hour and its difference
  from no adaptation.
- **Verdict rule.** A method reduces the gap in a setting if its share warned >= 3 s minus no adaptation (primary
  threshold) has a CI above 0. Worked: some method reduces the gap in both cross-application directions and in at
  least two of the three held-out tertiles per application; partly: in some setting; did not work: in none. Weights
  are never re-clipped after the results are seen.

### W5. An operator's view: cost-benefit and a reason for each alarm (registered before running)

**Part A (cost-benefit).** Per application, random forest IP/UDP, h = 1, budgets 1, 2, 5, 10, 20 FA/h (R1 rule).
- *Measured inputs* (five-draw means, profile-level CIs): alarms per monitored hour, FA/h, precision, share warned
  >= 3 s, correct alarms per monitored hour (alarms that credit an onset with a delivered warning >= 3 s; secondary:
  every crediting alarm), mean episode length of the onsets they warn (U3 episode, truncation flagged).
- *Assumed inputs* (stated as assumptions, never as measured): q = chance that acting on a correct alarm prevents or
  shortens the episode (0.2, 0.5, 0.8); f = share of the episode's degraded seconds saved when it works (0.25, 0.5,
  1.0); c = cost of acting on any alarm, in degraded-second equivalents (0, 1, 5).
- Per monitored hour: saved = correct alarms x q x f x mean warned-episode length; cost = alarms x c;
  net = saved − cost; saved per false alarm = saved / false alarms. The full 27-point grid per budget, and the cells
  where net > 0. Every figure and table built on q, f or c carries "assumed" in its title.

**Part B (a reason for each alarm).** Every alarm of the primary model (fa10) on the test calls of all 25 fold-draw
combinations. The fold models are refitted (stored scores reproduced at float32, asserted). TreeSHAP values
(shap.TreeExplainer, alarm class) are computed for the alarm rows.
- *Families* (fixed here): byte rate (bytes and its five context features), packet rate (pkts + 5), bursts
  (bursts + 5), packet timing (iat_mean, iat_std, iat_max + 5 context features of iat_mean), packet size (len_mean,
  len_std, len_min, len_max, len_med), silence (silent). Top family = the largest summed SHAP value.
- *Reasons* (eight templates, the value change taken from the row's own features): (1) byte rate fell X% below its
  10-s median (byte family, bytes_rel10 < 1); (2) byte rate rose X% above it (>= 1); (3) packet rate fell; (4) packet
  rate rose (pkts_rel10); (5) packet timing changed: mean gap between packets X% above or below its 10-s median
  (iat_mean_rel10); (6) burst count changed by X% (bursts_rel10); (7) packet sizes changed: mean size X% from the
  median of the previous 10 s; (8) a second without downlink packets (silence).
- *Reported*: reason shares for correct alarms (crediting an onset), false alarms and alarms during degradation;
  stability = for alarms (call, second) raised in two or more fold draws, the share of draw pairs giving the same
  reason; the three example timelines (fig4) annotated with their alarms' reasons.

### W4. Benchmark package (registered before building)

- **Location and layout.** `benchmark/` at the repository root, self-contained so it can be copied unchanged into a
  fresh public repository (release checklist item 5). Not published, no archive DOI. The licence remains open
  (checklist item 1); `benchmark/LICENSE` states that until the team decides.
- **Task definition** (`benchmark/TASK.md`): vcaml in-lab Meet and Teams calls (download script, SHA-256 checked),
  the R2 MMSys sample list, received-frame-rate label with shift +1, the onset rule, the scoring rule s + h + 1 <= t
  <= s + 11, 5 s cooldown, one-to-one matching, the masked-alarm rule, budgets 2, 5, 10, 20 FA/h (R1 rule), horizons 1,
  3, 5 s, the five fold assignments (`folds.csv`, seeds 2000-2004, test = k, validation = k + 1), the primary
  endpoint (share warned >= 3 s at 10 FA/h, h = 1) and profile-level CIs (B = 2000, seed 12345).
- **Score format.** CSV with columns draw, fold, call_id, second, score (optionally horizon): for fold k, the
  scores of the model trained without folds k and k + 1, on the calls of folds k (test) and k + 1 (validation).
- **One evaluation command** (`evaluate.py --scores <csv> --app <app> [--horizon h]`): thresholds per fold from the
  validation calls only (R1 rule), scoring on the test calls; prints and writes the standard table per budget:
  share warned >= 3 s, recall, FA/h, median delivered warning, with five-draw means and profile-level CIs.
- **Scoring code.** A standalone copy of the onset, mask, alarm and scoring functions (numpy and pandas only).
  Equality with `v2/qoe_common.py` is tested on every in-lab call.
- **Reference results**, produced by the same command from exported scores: random alarms, traffic-change rule,
  random forest IP/UDP and IP/UDP + RTP (score store), histogram gradient boosting and logistic regression (T7
  settings, refitted on the score-store folds), the GRU (T6 settings). V3 is absent (Round 5 not run). Acceptance:
  the random forest, traffic rule and random alarms reproduce the score-store results exactly, and the GRU matches
  T6's per-call results.
- **Example model.** Logistic regression in under 30 lines, from a features file written by `prepare.py`.
- **Quality.** Unit tests for the scoring rule on hand-made cases: a hit, a late warning, a false alarm, two alarms
  for one onset, an alarm during an episode, the cooldown; plus the equality test above. Version 0.1.0 and a
  changelog.
- **Done when** a new user can install, download and evaluate the example model with three commands from the
  README.

### V1. Features relative to the call's own last 10 seconds (registered 2026-11-20, before running; V2-V4 not run)

- **Why.** W2 found source and target traffic almost separable (domain AUC 0.92-0.995), so re-weighting had no
  overlap to work with. V1 removes each call's absolute level, so that traffic is described by how it changes, not by
  how much there is.
- **Features.** For each of the 32 IP/UDP features x at row s, with m_s = the median of x over rows s−10 .. s−1 of the
  same call (the rows that exist; none: r_s = 0): r_s = (x_s − m_s) / (|x_s| + |m_s| + 1e-12). This is the symmetric
  relative change, bounded in [−1, 1], 0 when both are 0, and causal (the median uses only earlier rows). V1 = these
  32 features only. Secondary: V1 + the 32 absolute features (64).
- **Model and rules.** Random forest with the fixed settings, h = 1, the main grid's targets, masks, alarm policy and
  scoring. IP/UDP (32 features) is the comparison, on the same folds and calls.
- **Settings.**
  (a) In-application: score-store folds (25 fold-draw combinations), fa10 threshold on validation calls.
  (b) Cross-application (primary): R3 folds and source splits. Threshold = source fa10 (as the transfer experiment);
  secondary = R3 rate matching on the unlabelled target calls outside the test fold.
  (c) Throughput hold-out: U4's split; threshold = source fa10 (as U4); secondary = rate matching on the held-out
  tertile's other calls (W2's split, seed 3000 + draw).
  (d) Real-world captures (U6b, all 939): alarms per monitored hour of the 25 fold models at their fa10 thresholds,
  cluster bootstrap over folders.
- **Overlap diagnostic.** Domain-classifier AUC (W2 method: logistic, five call-grouped folds) for IP/UDP and V1 on
  the same rows, in (b), (c) and (d).
- **Reported.** Share warned >= 3 s, recall, FA/h; paired differences V1 − IP/UDP (five-draw means, profile-level CIs);
  for (d) the alarm rate and its difference.
- **Verdict rule.** Worked: in (b), V1 − IP/UDP has a CI above 0 in both directions. Partly: in one direction, or only in
  (c) (CI above 0 in at least two of the six held-out tertiles). Did not work: neither. The in-application difference
  (a) is reported as the cost; a CI below 0 there is flagged with the verdict. The AUC change is reported whatever the
  verdict.

### X1. Real-network Teams calls (MMSys 2024 testbed set): step 1, feasibility only (registered 2026-11-20, before any label was read)

No model is run in step 1. Step 2 (the main evaluation) is planned separately and runs only if the bar below is met.

- **Data.** Testbed set of the ACM MMSys 2024 bandwidth-estimation challenge: 18,860 peer-to-peer Microsoft Teams
  calls between testbed nodes on real ISPs (wired and wireless), 5 archives, 35.5 GB. Per call: `policy_id`, 150
  observations every 60 ms, bandwidth predictions, video and audio quality (predicted 0-5 score per 60 ms step). The
  probe before this plan read 3 calls (fields and lengths only) and the `policy_id` of 60 other calls; no label
  statistic was computed.
- **Sample.** 1,500 calls drawn uniformly without replacement (numpy seed 2026) from all JSON members, sorted by archive
  then name, read with HTTP range requests (as R2). The list is saved before any label is read.
- **Grouping.** The data carry no node or node-pair identifier, so pairs cannot be counted or used. Unit = the call.
  Sensitivity: clusters of 100 consecutive call numbers (a proxy for collection batches; unverified). Possible
  correlation between calls on the same path is a stated limitation.
- **Primary group.** Policies are opaque (v0-v5). The documentation says Kalman-filter, WebRTC and ML estimators were
  used, but not which is which, so the stock estimator cannot be identified. Primary = all policies pooled.
  Secondary = the policy with the most calls in the sample (decided by count, label-free). Every policy is reported.
- **Per-second label.** The mean of the 60 ms video-quality values whose step falls in the second (step i in second
  floor(0.06 i)), if >= 50% of that second's steps have a value; otherwise missing.
- **Onset rule** (mirrors vcaml): first 10 s ignored; baseline = median of the last 10 non-degraded labelled seconds
  (>= 5 needed), and >= 2.5; a second is degraded if quality <= baseline − 0.5; onset = first second of >= 2 consecutive
  degraded seconds; the episode lasts until quality > baseline − 0.25. Registered sensitivity: drop 1.0 (degraded if
  <= baseline − 1.0; recovery above baseline − 0.5). No label shift: the score is computed on received video for that
  60 ms step (stated as an assumption).
- **Bar for step 2:** at the 0.5 drop, >= 100 onsets in >= 50 calls in the primary group.
- **Reported.** Onsets and calls with onsets, per policy and in total, at both drops; call lengths; share of missing
  per-second quality (all seconds; within ±5 s of onsets). Label timing around onsets: (i) share of onsets with a
  missing second in t−3..t+1; (ii) share of abrupt onsets (quality falls >= 0.5 between second t−1 and t); (iii) median
  number of seconds from the last second within 0.1 of the baseline to the onset. Feature groups (mapping table): of the
  15 features, observable from IP/UDP headers (receiving rate, received packets, received bytes, mean inter-arrival
  time, inter-arrival standard deviation "jitter"); needs RTP headers (loss ratio, average lost packets, video, audio
  and probing packet shares); needs sender timestamps, endpoint only (queuing delay, delay, minimum seen delay, delay
  ratio, delay average-minimum difference). Layout (R2): feature f occupies observations 10f..10f+9; slots 0-4 are 60 ms
  intervals (slot 0 the most recent), slots 5-9 are 600 ms intervals.

### X1 step 2. Early warning on the real-network Teams calls (registered 2026-11-20, after step 1, before any feature or model was computed on these calls)

Step 1 met its bar (981 onsets in 585 of 1,500 calls at the 0.5 drop). Step 2 uses the same 1,500 calls (`x1_sample.csv`)
and the per-second data saved in step 1; no call is re-read. The step 1 onset rule is unchanged. Everything below is
fixed before any feature, label lag or score is computed.

- **Stage A, label lag (computed and committed before any model is fitted).** The quality score comes from a model that
  may smooth over time, so its drops can lag the network. Per call, first differences of the per-second receiving rate
  (Δr) and of the per-second quality (Δq) over seconds >= 10 where both exist. For L = −5..5, the Pearson correlation of
  Δq(t) with Δr(t − L), pooling the (t, t − L) pairs of all 1,500 calls. L* = the L with the largest correlation.
  Primary label shift S = max(L*, 0): the label of second t becomes the quality of second t + S (as the vcaml shift). This
  lag mixes any delay of the score with any true lead of the network over the score, so shifting by it is conservative.
  Descriptive only: the per-call best lag (`best_lag`, 5 s range) distribution. Registered sensitivities: shifts 0,
  S − 1 and S + 1 (each one that differs from S; a negative shift moves the label later).
- **Labels and masks.** Onsets from the (shifted) per-second quality with the step 1 rule (drop 0.5; startup 10 s;
  baseline median of the last 10 non-degraded seconds, >= 5, >= 2.5; >= 2 degraded seconds; episode until quality >
  baseline − 0.25). Scored seconds: >= 10 s, labelled, outside an episode. Alarms run on every second >= 10 s (label-free),
  as in vcaml; an alarm in an unscored second is not a false alarm. Sensitivity: drop 1.0 labels (recovery margin 0.5).
- **Features (per second s, from the 60 ms steps that fall in second s; missing values 0).** IP/UDP setting: the mean of
  the most recent 60 ms value (slot 0) of the five IP/UDP features (receiving rate, received packets, received bytes,
  mean inter-arrival time, inter-arrival standard deviation), plus the main pipeline's history transforms (`add_context`:
  relative to the median of the previous 10 s, 3 s and 5 s means, 5 s standard deviation, 4 s slope) applied to the
  analogues of the columns they are applied to in vcaml (packets, bytes, mean inter-arrival time; vcaml's fourth column,
  bursts, has no analogue): 20 features. RTP setting: the same plus the five RTP-equivalent base features (loss ratio,
  average lost packets, video, audio and probing packet shares): 25. The five delay features (sender timestamps,
  endpoint only) and the 600 ms slots are never used.
- **Model, folds, thresholds, scoring.** Random forest with the main settings (200 trees, min_samples_leaf 5,
  balanced_subsample, random_state 0). Targets and credit window as vcaml (corrected window, WMAX 10), h = 1, 3, 5 s.
  Groups = blocks of 100 consecutive call numbers (the closest proxy to a testbed path; true paths are unknown); each
  block lies in one fold. Five folds balanced by onsets (`make_folds`), five draws (seeds 2000-2004); test fold k,
  validation fold k + 1, training the rest. Thresholds on validation calls: fa10 (largest validation recall with <= 10
  false alarms/h); fa5 and fa20 secondary. Cooldown 5 s, one-to-one matching, processing time 0.083 s, as vcaml.
- **Primary endpoint.** Share of onsets warned with >= 3 s delivered warning, random forest, IP/UDP, h = 1, fa10, shift S,
  all policies pooled; five-draw mean. Secondary: each policy (v1 named: the challenge paper calls it the
  best-performing behaviour policy; neither the challenge documents nor the paper say which ID is the stock WebRTC
  estimator, so that group cannot be formed), h = 3 and 5, fa5 and fa20, recall, test false alarms/h.
- **Comparisons (paired, same resamples).** (i) Random alarms: uniform random scores (seeded with the folds), threshold
  by the same fa10 rule. (ii) Byte-rate rule (H2 analogue): score = clip(1 − bytes relative to the previous 10 s median,
  0, 1), same threshold rule. (iii) RTP minus IP/UDP (H3 analogue). (iv) Negative control: the onset lists permuted
  across training calls in every fold (seeds 3000 + 10 r + k, as T3a), h = 1, IP/UDP.
- **Decline start (T4 analogue).** For each onset t with baseline b, walk back from t − 1 while quality < b − 0.25; the
  decline start d is the earliest second of that run (d = t if quality(t − 1) >= b − 0.25; the walk stops at a missing
  label, the startup or an earlier episode). For credited alarms (fa10, h = 1), warning before the decline start =
  d − s − 1 − 0.083 s; shares of onsets with >= 0, >= 1 and >= 3 s, for the IP/UDP and RTP models, the byte-rate rule
  and random alarms.
- **Intervals.** Primary: block bootstrap (blocks of 100 call numbers resampled, B = 2000, seed 12345) of the five-draw
  mean. Call-level bootstrap reported alongside. Per-policy intervals resample the blocks of that policy's calls.
- **Verdict rule.** Worked: primary share minus random alarms has a block-bootstrap 95% CI above 0 at shift S. Partly:
  the CI is above 0 at shift 0 only, or with call-level intervals only. Did not work: otherwise. The byte-rate and RTP
  comparisons are reported as estimates with CIs, not part of the verdict.
- **Not run: training on vcaml Teams and testing here.** It needs per-second packet and byte counts defined identically.
  They are not: vcaml counts every downlink packet in a capture with its captured length; the testbed counts what the
  receiving endpoint reports per 60 ms interval (units stated only as bps and bytes, no packet-level definition), and its
  inter-arrival times are endpoint receive times, not capture times. By the condition given, the test is skipped.
- **Limits stated in the write-up.** The label is a predicted quality score (0-5), not frame rate; the data are 60 ms
  interval summaries, not packets (the paper's 32 IP/UDP features cannot be built); true network paths are unknown;
  no licence is stated for these data.

## Round 8: analyses prompted by an external review of the paper draft (written 2026-11-21, before running)

All three are **post hoc**: they were added after every result above had been seen, because a reviewer of the paper
draft asked for them. They are reported as such and change no registered verdict. Common settings unless stated: random
forest with the main settings, IP/UDP, h = 1; the stored scores and folds of `42_score_store.py` (vcaml Meet and Teams)
and of X1 step 2 (testbed); five draws; vcaml intervals from the profile-level bootstrap and testbed intervals from the
block bootstrap (B = 2000, seed 12345) of the five-draw mean, paired across methods.

### Y1. Comparison at matched realised false-alarm rates (retrospective)

- **Why.** Thresholds set on validation calls for the same budget reach different test FA/h for different methods
  (Meet: 9.9 for the model, 3.9 for the byte-rate rule, 5.1 for random alarms), so the main comparison mixes ranking
  with calibration.
- **Methods.** vcaml: random forest IP/UDP and IP/UDP + RTP, byte-rate rule, random alarms (stored test scores).
  Testbed: random forest IP/UDP, byte-rate rule, random alarms. The testbed scores were not saved by X1 step 2; they are
  rebuilt with its code (same calls, folds, seeds, random scores and models). Check, asserted: the rebuilt fa10
  per-call results equal the saved X1 step 2 parts exactly. If not, the testbed part is not reported.
- **Operating point.** Per draw and method, one threshold over the pooled test scores of the five test folds. Candidates
  are the distinct values of the pooled monitored test scores at quantile levels 1 - 10^-x, x = 0.5, 0.52, ..., 5.5.
  share_at(b) is the largest share of onsets warned >= 3 s among candidates whose pooled test FA/h (the paper's
  definition) is <= b, for b in {2, 5, 10}. It is recomputed inside every bootstrap resample. The thresholds use test
  labels, so these are oracle operating points: they compare rankings at an equal realised rate and are not deployable.
- **Comparisons.** Model - random alarms, model - byte-rate rule, and (vcaml) RTP - IP/UDP, at each b.
- **Verdict rule.** Worked: model - random alarms has a 95% CI above 0 at every b in all three datasets. Partly: in some
  cells. Did not work: in none. The rule and RTP comparisons are reported as estimates with CIs.

### Y2. Alarm accounting and the end of a call (descriptive)

- **At the primary point (fa10)**, for the four vcaml methods and the three testbed methods (testbed from the saved X1
  step 2 parts), the following.
  - Rates per monitored hour (every second after the 10 s startup): all alarms; all unmatched alarms (including those
    inside degraded episodes and in seconds without a label); alarms during degradation.
  - The false alarms per unmasked hour as reported.
  - Precision three ways: credited / (credited + false) as reported; credited / all alarms; credited with >= 3 s
    delivered warning / all alarms.
- **End of a call.** The share of false alarms raised in the last 11 s (WMAX + 1) of their call, whose credit window
  runs past the end of the data, next to the share of unmasked monitored time in those seconds. Also the FA/h with
  those seconds removed from both numerator and denominator.
- **Verdict.** Worked if computed for every cell (descriptive; no decision rule).

### Y3. Call-age baseline

- **Model.** The random forest (main settings) with one input, the elapsed seconds since the call's first labelled
  second (row index s). Same training rows, targets, folds, fa10 threshold rule and scoring as the primary model, in
  vcaml Meet and Teams and on the testbed.
- **Comparisons.** Model (IP/UDP) - call age; call age - random alarms.
- **Verdict rule.** Worked (the warning is not explained by call age): model - call age has a 95% CI above 0 in Meet,
  Teams and the testbed. Partly: in one or two. Did not work: in none.

**Script.** `v2/82_review_analyses.py` (`--testbed` rebuilds the testbed scores and fits the call-age models there;
`--vcaml` fits the call-age models on vcaml; `--summary` writes `results/final/y1_matched_rate.csv`,
`y2_alarm_accounting.csv` and `y3_call_age.csv`, with `_meta.json`).

## Round 9: analyses prompted by a second review of the revised draft (written 2026-11-24, before running)

All three are **post hoc**, added after every result above had been seen, because a second review of the revised draft
asked for them. They change no registered verdict. Common settings as in Round 8 (random forest, main settings, IP/UDP,
h = 1, fa10; five draws; profile-level bootstrap for vcaml, block bootstrap for the testbed, B = 2000, seed 12345, paired
across methods) unless stated. Known before writing this plan: in the score store (`42_score_store.py`) the fallback
was used at 10 and 20 FA/h in 0 of 25 fold-draws for every stored method (random forest IP/UDP and IP/UDP + RTP,
byte-rate rule, random scores) at h = 1, 3, 5; the call-age model of Y3 met 10 FA/h in 0 of 25 lab fold-draws per
application; the CUSUM thresholds of T6 are equal at 5, 10 and 20 FA/h in 49 of 50 fold-draws.

### Z1. Threshold rule with a zero-alarm option

- **Why.** The registered rule (`05_cv_eval.budget_thr`) uses the highest candidate when no candidate meets the budget on
  validation, so a method can exceed its budget instead of staying silent. A method should be allowed to raise no alarm.
- **Rule.** Zero-alarm rule: the registered rule with one more candidate, a threshold above every score, which raises no
  alarm and always meets the budget. Where some candidate meets the budget it picks the same threshold as the registered
  rule; otherwise it raises no alarm on that test fold. (R1 already did this at low budgets.)
- **Audit.** For every threshold-based result in the paper at 10 FA/h, count the fold-draws in which no candidate met
  the budget on validation:
  - score store: every method, h and budget, from the stored flags;
  - testbed (X1 step 2): random forest, byte-rate rule, random alarms and call age at 5, 10, 20 FA/h; the validation
    tables are rebuilt with the code of `82_review_analyses.py --testbed` (same models), and the rebuilt thresholds must
    equal the saved ones (asserted);
  - CUSUM and GRU (T6): refitted with the code of `48_temporal_baselines.py` (same folds, seed 0, one thread); the
    rebuilt test parts must equal the saved T6 parts (reported, and the audit is not reported for a method that does not
    reproduce);
  - logistic regression and gradient boosting (main grid, T7): thresholds were not saved; a fold-draw provably met
    10 FA/h when its fa10 and fa5 alarms differ on some test call (the fallback picks the same highest candidate for
    every unmet budget); the others are reported as undetermined;
  - analyses whose flags were neither stored nor cheaply rebuilt (S1, U1, U4, R3/W1/W2 transfer, V1, R4) are listed as
    not audited.
- **Recomputation.** Every affected cell reported in the paper is recomputed with the zero-alarm rule (validation
  thresholds; deployable), with paired CIs against the random forest.
- **Verdict rule.** Worked: under the zero-alarm rule, model - call age has a 95% CI above 0 in Meet, Teams and the
  testbed, and model - CUSUM has a 95% CI above 0 in Meet and Teams. Partly: some of these. Did not work: none.

### Z2. Call age kept, network features swapped between calls

- **Why.** A single-input call-age model may miss interactions between call age and the traffic; a control that keeps
  each second's call age but breaks the link between the traffic and the call's own future is stronger.
- **Design.** Test-time swap. Each test call (recipient) receives the random forest's per-second test scores of another
  test call (donor) of the same test fold (same model and validation threshold), truncated to the recipient's length:
  second s of the recipient gets the donor's score at its second s, computed from the donor's own traffic. Donors are
  calls of a different profile (vcaml; each profile is one call within an application) or of a different block of 100
  call numbers (testbed), at least as long as the recipient, drawn uniformly with replacement; 20 draws of the donor
  assignment per draw (seeds `default_rng([5000 + r, j])`), whose per-call counts are averaged. The recipient's onsets,
  mask and the fold's fa10 threshold score the alarms. Recipients without an eligible donor are dropped from both arms
  (count reported).
- **Comparisons.** Model (own traffic) - swapped, and swapped - random alarms, in Meet, Teams and the testbed.
- **Verdict rule.** Worked (the warning needs the call's own traffic, beyond its age): model - swapped has a 95% CI above
  0 in all three datasets. Partly: in one or two. Did not work: in none.

### Z3. Testbed bootstrap block size

- **Design.** The X1 step 2 primary results (fa10, h = 1; saved parts, no refit) with bootstrap blocks of 50, 100
  (registered) and 200 call numbers, and calls as units. Block 100 must reproduce `x1_step2.csv` exactly (asserted). Folds
  are unchanged (blocks of 100).
- **Quantities.** Share of onsets warned >= 3 s for the random forest, byte-rate rule and random alarms; FA/h; model -
  random alarms; model - byte-rate rule.
- **Verdict rule.** Worked: model - random alarms and model - byte-rate rule have 95% CIs above 0 at every block size and
  with calls as units. Partly: at some. Did not work: at none.

**Script.** `v2/83_review2_analyses.py` (`--testbed` rebuilds the testbed validation tables, `--t6` refits CUSUM and GRU,
`--summary` writes `results/final/z1_*.csv`, `z2_swap.csv`, `z3_block_size.csv` and `z_review2_meta.json`).

### Z4. Detect the present, then alarm (registered 2026-11-24, after a third review, before running)

- **Why.** A third review asked how much of the warning is forecasting and how much is early detection of a drop
  already under way: estimate the current frame rate from IP/UDP features (as the vcaml paper does) and alarm when the
  estimate falls.
- **Detector.** A random forest regressor (main settings: 200 trees, minimum leaf 5, random_state 0) on the same 32
  IP/UDP features of second s, trained on the labelled rows (finite frame rate) of the training calls to estimate the
  frame rate of the same second s (the label after the 1 s shift). Score at s: 1 - est(s) / median(est(s-10..s-1)),
  0 when fewer than 5 earlier rows exist; a higher score is a larger estimated fall. Same folds (score store), same
  fa10 threshold rule on the validation calls (budget flags reported; zero-alarm rule of Z1 alongside if any fold falls
  back), same credit window (h = 1) and scoring as the primary model. vcaml Meet and Teams only (the testbed has no
  frame rate).
- **Reported.** Share warned >= 3 s, FA/h, recall; mean absolute error of the frame-rate estimate on test seconds;
  model - detector and detector - random alarms (paired CIs).
- **Verdict rule.** Worked (the warning goes beyond detecting the present): model - detector has a 95% CI above 0 in
  Meet and Teams. Partly: in one. Did not work: in neither.

**Script.** `v2/83_review2_analyses.py --nowcast` (fits) and `--summary` (adds `results/final/z4_nowcast.csv`).
