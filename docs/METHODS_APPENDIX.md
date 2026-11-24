# Methods appendix

Every rule below is the one in the code (`v2/qoe_common.py`, `v2/05_cv_eval.py`, `v2/rtp_features.py`,
`v2/receiver_stats.py`); constant names are given where a reader may want to check them.

## A.1 Data

- **Calls.** vcaml in-lab release: Google Meet, Microsoft Teams and Cisco Webex calls in Chrome, each under one
  emulated downlink throughput profile derived from an M-Lab NDT trace. Within an application, every impairment
  profile is used by exactly one call; most profiles occur in all three applications.
- **Per call:** a packet capture (per packet: capture time, IP/UDP length, hashed source and destination address,
  RTP header fields where the payload parses as RTP) and a `chrome://webrtc-internals` dump with the receiver
  statistics, sampled about once per second.
- **Analysed set.** Calls whose downlink is RTP-dominated: at least 90% of the downlink bytes after the first 10 s
  belong to valid RTP streams (>= 50 packets and >= 90% of consecutive sequence numbers stepping by +1), and a video
  stream exists. This gives Meet 299 calls (45 onsets in 37 calls, 2.06 h of scored time), Teams 289 calls (132
  onsets in 87 calls, 3.21 h) and Webex 298 calls (21 onsets; descriptive only).
- **Direction.** Addresses are hashed. The client is the address present, as source or destination, in the most
  packets; downlink packets are those sent to the client by another address.

## A.2 Ground truth

- **Received frame rate.** From the cumulative `framesReceived` counter of the inbound video track with the most
  frames: fps(k) = (frames received between consecutive samples) / (their real spacing). The real spacing comes
  from counter and rate pairs that webrtc-internals computes with the true sample times (packets, then bytes, then
  an audio track's packets). Samples are placed on a 1 s grid by their reconstructed times; two samples in one grid
  second are pooled (frames / time). A grid second without a sample is missing, never 0 fps.
- **Alignment.** Grid second k starts at the first sample time t0. Packet row s covers capture times
  [t0 + s, t0 + s + 1). Label shift +1: the label of row s is fps(s + 1), which corrects the offset between the
  statistics clock and the capture.

## A.3 Onsets and scored seconds

- **Baseline.** From second 10 on, b(t) = median of the last 10 labelled seconds that were not degraded; at least 5
  are required, otherwise b(t) is undefined.
- **Degraded second.** fps(t) <= 0.6 b(t), with b(t) >= 10 fps (no events while the call delivers less than
  10 fps, for example with the camera off).
- **Onset.** The first second of a run of >= 2 consecutive degraded seconds.
- **Episode.** From the onset until fps first exceeds 0.8 b(onset).
- **Scored seconds (mask).** Seconds after the first 10, with a label, outside every episode.

## A.4 Prediction task and scoring

- **Rows.** Row s holds the features of the downlink packets in second s. The model outputs a score per row.
- **Alarm policy (label-free).** An alarm fires at row s if score(s) >= theta, s >= 10, and no alarm fired in the
  previous 5 rows (s - s_last > 5).
- **Matching.** An alarm at row s can be credited to an onset at second t if s + h + 1 <= t <= s + 11 (horizon h,
  at most 10 s of warning). Matching is one-to-one: onsets are taken in time order and each takes the earliest
  unused alarm in its window.
- **Delivered warning** = t - s - 1 - 0.083 s, the time from the end of row s plus a measured worst-case feature
  and inference time of 83 ms to the start of the onset second.
- **Primary endpoint.** Share of onsets warned with a delivered warning >= 3 s (h = 1, so t - s >= 5).
- **False alarms.** Unmatched alarms in scored seconds. Unmatched alarms in masked seconds (mostly inside a
  degradation) are counted separately and are not false. FA/h = false alarms / scored hours. Recall = warned
  onsets / onsets; precision = warned / (warned + false alarms).
- **Training target.** y(s) = 1 if some onset t satisfies s + h + 1 <= t <= s + 11, else 0. Only scored rows are
  used for training.

## A.5 Features (all causal: row s uses packets up to the end of row s)

IP/UDP setting, 32 features. Per second s, over downlink packets i with capture time in second s:

| Feature | Definition |
|---|---|
| pkts | number of packets |
| bytes | sum of IP/UDP lengths |
| len_mean, len_std, len_min, len_max, len_med | statistics of the packet lengths |
| iat_mean, iat_std, iat_max | statistics of the inter-arrival gaps t_i - t_(i-1) (previous downlink packet, possibly in an earlier second) |
| bursts | number of gaps > 5 ms (bursts started) |
| silent | 1 if no packet, else 0 |

Context for x in {pkts, bytes, bursts, iat_mean}:
- rel10(s) = x(s) / median(x(s-10..s-1)), using >= 3 values, else 1;
- m3, m5 = mean of x(s-2..s) and x(s-4..s);
- std5 = standard deviation of x(s-4..s) (>= 2 values);
- slope5 = (x(s) - x(s-4)) / 4.

Undefined values become 0.

The other feature sets are:
- **RTP setting, 98 features.** The 32 above, plus 13 RTP features per second (frames completed, frame size mean
  and maximum, media-time and arrival-time frame gaps and their ratio, lost, out-of-order and duplicate packets,
  sequence restarts, packets and bytes of other payload types, RFC 3550 jitter), a no-video flag, and m3, m5,
  std5 and slope5 of each. Streams are selected causally from the packets seen so far. Exact formulas are in
  `v2/FEATURE_DICTIONARY.md`.
- **Frame-rate history (privileged baseline), 12 inputs.** Row s sees the labels up to s - 1 (1 s reporting
  delay). The inputs are:
  - x, the latest visible value, and the four values before it;
  - the median m of the 10 visible values before x;
  - x and its two predecessors divided by m;
  - the minimum of the last 3 divided by m;
  - the 4-step slope;
  - the number of missing values among the last 5.
- **Receiver statistics (privileged, Round 3).** 22 webrtc-internals statistics of the label track on the label
  grid, with the same 1 s delay:
  - rates of packets received and lost, bit rate, frames dropped, key frames, NACK, PLI, FIR, freezes, freeze
    time, pauses and pause time;
  - per-frame jitter-buffer delay, decode time, processing delay, inter-frame delay mean and standard deviation,
    QP and bytes per frame;
  - current jitter and frame width and height;
  - plus rel10, m3, m5, std5 and slope5 of bit rate, packets lost, jitter-buffer delay and bytes per frame
    (42 inputs in total).

## A.6 Models and baselines

- **Random forest (primary model).** scikit-learn `RandomForestClassifier(n_estimators=200, min_samples_leaf=5,
  class_weight="balanced_subsample", random_state=0)`; sqrt(features) per split, bootstrap, Gini. Never tuned.
- **Logistic regression.** Standardised features, `LogisticRegression(class_weight="balanced", max_iter=2000)`.
- **Gradient boosting.** `HistGradientBoostingClassifier(max_iter=150, learning_rate=0.1,
  class_weight="balanced", early_stopping=False, random_state=0)`.
- **Traffic-change rule.** score = clip(1 - bytes_rel10, 0, 1).
- **Random alarms.** Uniform scores (seed 2000 + draw).
- **Telemetry baseline.** The random forest on the frame-rate history.

## A.7 Validation, thresholds and transfer

- **Folds.** Five folds by impairment profile.
  - Profiles are shuffled (numpy seed 2000 + r).
  - Profiles with onsets are taken in decreasing onset count and assigned to the fold with the fewest onsets
    (ties: fewest profiles).
  - Onset-free profiles go to the smallest fold.
- **Fold roles.** Test fold k, validation fold k + 1 (mod 5), training on the other three. Five draws, r = 0..4.
- **Threshold (fa10).** Candidates are the quantiles of the validation scores on scored rows at 50 levels from 0.50
  to 0.99 and 20 levels from 0.991 to 0.9995. The chosen candidate has the highest validation recall among those
  with validation FA/h <= 10 (ties: fewer FA/h); if none qualifies, the highest candidate is used. The test calls
  are never used for training or threshold choice.
- **Transfer.** Folds over the union of both applications' profiles. The model and threshold come from the source
  application's training and validation calls, and it is tested on the target application's test fold.

## A.8 Statistics

- **Pooling.** Metrics are pooled over the test calls of all five folds within a draw, then averaged over the five
  draws.
- **Confidence intervals.** 95% percentile bootstrap over impairment profiles, B = 2000, seed 12345. Within an
  application each profile is one call, so this equals the call-level bootstrap. The same resamples are applied to
  every draw and every method: the five-draw mean is recomputed inside each replicate, and differences between
  methods are paired.
- **Decisions.** A difference is called significant when its interval excludes 0. Comparisons between applications
  resample the shared profiles jointly.
- **Software.** Python 3.13, numpy 2.3, pandas 2.3, scikit-learn (versions in each `*_meta.json`).
  `v2/reproduce_final.sh` regenerates every table and figure.
