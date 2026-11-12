# Protocol v2 (frozen)

Frozen with git tag `protocol-v2-frozen`, before any model was trained or evaluated on RTP features.
Any later change to a definition, rule, metric or analysis listed here is a **deviation**: it is logged in
[`../docs/CHANGELOG.md`](../docs/CHANGELOG.md) and in the deviations section at the end of this file, with its reason
and whether it changes reported numbers.

## 1. Claim under test

How much **delivered** early warning of sustained received-frame-rate degradation can a passive network observer
obtain from IP/UDP packet statistics, and how much does RTP header visibility add, using strictly historical inputs
and held-out-call evaluation?

The outcome is an application-performance measure (received frame rate). It is not a complete measure of user
experience, and a frame-rate drop alone does not establish a network cause.

## 2. System model and visibility

- **Sender:** the remote meeting participant / media server of Meet, Teams or Webex (vcaml in-lab testbed).
- **Receiver:** the instrumented Chrome client whose WebRTC statistics give the ground truth.
- **Observation point:** the receiving client's access link. The observer sees packets in both directions, but every
  model input uses the **downlink** (packets to the client) only.
- **Monitored unit:** one call = all downlink UDP packets addressed to the identified client during the call. The
  client address is identified from IP addresses only (the most frequent hashed address; relay tie-break by peer count),
  decided per call.
- **IP/UDP setting:** packet arrival time, IP source/destination and UDP length. No RTP field is used for feature
  computation, call association or packet selection (`qoe_common.load_packets`; tested by `tests/test_no_rtp.py`).
- **RTP setting:** the IP/UDP inputs unchanged, plus RTP header fields (SSRC, payload type, sequence number, timestamp,
  marker), which SRTP leaves unencrypted. The video stream is selected **causally** from the packets seen so far;
  this selection is an additional visibility assumption of the RTP setting only.
- **Ground truth:** receiver-side WebRTC `framesReceived` on the inbound video track. It is used to define onsets and to
  score alarms, and never as a model input, threshold input or alarm-suppression input. The one exception is the
  privileged telemetry baseline (section 6), which is labelled as such and is not a deployable method.
- **Derived metrics are named for what they measure.** `iat_*` features are packet inter-arrival statistics, not delay
  or RFC 3550 jitter. `rtp_jitter_rfc3550_ms` is RFC 3550 interarrival jitter. RTP timestamps are media-clock values.
  Definitions: [`FEATURE_DICTIONARY.md`](FEATURE_DICTIONARY.md).

## 3. Data

- vcaml in-lab release, `in_lab_data.zip`, SHA-256 `22ab635634fadde232e3ede09705030777c01f9adb554e36f224461b97d4d453`;
  per-file checksums in `results/data_checksums.csv`.
- 893 calls (Meet 300, Teams 293, Webex 300); 4 fail to build (logged).
- **Call set for every comparison between settings:** the RTP-eligible calls (`results/rtp/rtp_calls.csv`,
  `eligible = True`: at least 90% of downlink bytes after startup are valid RTP and a video SSRC exists). Both settings
  are evaluated on exactly this set (`--call-set rtp_eligible`). No excluded call contains an onset.
- Real-world vcaml data is not used: no clip reaches 30 s, so the onset rule cannot fire.

## 4. Label and alignment

- **Label:** received frame rate = increase in `framesReceived` between consecutive stats samples divided by the real
  sample spacing, placed on a 1 Hz grid; seconds without a sample are missing (never 0 fps).
- **Alignment:** label shift +1 s for every app, fixed from the bitrate-versus-received-bytes lag check
  (`26_label_v2_check.py`), which does not involve any forecasting model or result. Remaining uncertainty is reported:
  the best lag is +1 s for 54% of Meet calls, 92% of Teams calls and 96% of Webex calls. Shifts 0 and +2 are
  sensitivity runs only.

## 5. Events and the warning task

- **Onset** at second t: fps <= 0.6 x baseline for at least 2 consecutive seconds, where the baseline is the median of
  the last 10 labelled, unflagged seconds (at least 5 needed; no time limit on how far back). The first 10 s of a call
  are skipped and baselines under 10 fps give no events. The onset is the first second of the qualifying run; the
  second second only confirms persistence, offline.
- **Episode:** from the onset until fps is back above 0.8 x the onset's baseline; the extension stops at the first
  missing label second. Unmatched alarms inside an episode are reported as `deg_alarms`, not false alarms.
- **Decision time:** the end of feature row s (all packets with arrival time before t0 + s + 1).
- **Task ("within" form):** an alarm on row s is credited for an onset at t if s + h + 1 <= t <= s + 11, for
  h in {1, 3, 5}. "Within" does not guarantee h seconds of warning, so warning is always reported as delivered
  warning.
- **Delivered warning** of a credited alarm = t - s - 1 - 0.083 s, where 0.083 s is the measured maximum feature
  extraction plus inference time per row (`25_processing_time.py`).
- **Alarm policy (label-free):** alarm when score >= threshold, every second after the first 10 s, then a 5 s
  cooldown. Matching is one-to-one (each onset takes the earliest unused alarm in its window). Further alarms in an
  already credited window count as false. False alarms per hour use monitored hours outside episodes;
  `fa_per_hour_strict` (all unmatched alarms over all monitored hours) is reported beside it.

## 6. Methods

All learned methods use fixed hyperparameters (no tuning anywhere).

| Method | Inputs | Role |
|---|---|---|
| `random_forest` | setting features | **primary model** |
| `logreg`, `hgb` | setting features | secondary models |
| `traffic_change` | `clip(1 - bytes_rel10, 0, 1)` | rule baseline |
| `random` | uniform scores | chance curve |
| `vr_<model>` | random scores fired at the model's alarm count **on the validation fold**, 100 seeds | **primary random control** |
| `rm_<model>` | random scores fired at the model's test alarm count | second control |
| `telemetry_rf` | received fps up to row s - 1 only (1 s export delay), same random forest | **privileged receiver-telemetry baseline**: not observable by a passive observer, not an upper bound |

## 7. Evaluation

- **Splits:** grouped 5-fold cross-validation over impairment-profile groups; test = fold k, validation = fold k + 1,
  train = the rest. Five fold draws (seeds 2000-2004). Thresholds are chosen on validation calls only.
- **Operating points:** validation-selected budgets of 5, **10** and 20 false alarms per hour (**10/h is primary**),
  with the false-alarm rate reached on test reported beside every recall. The valF1 threshold (maximum event F1 on
  validation) is secondary.
- **Uncertainty:** call-level bootstrap (B = 1000, seed 12345; every impairment-profile group holds one call), with
  identical resamples for every method so differences are paired. Headline numbers are the mean over the five draws,
  with the range across draws and the bootstrap CI of the mean.
- **Primary endpoint:** share of onsets warned with delivered warning >= 3 s, random forest, h = 1, fa10 rule.
  Secondary: >= 5 s, recall and F1 at every rule and horizon.
- **Descriptive rule:** an app-and-setting cell with fewer than 20 calls containing an onset (Webex under this label:
  14) reports counts and point estimates only, with no CI and no ranking.

## 8. Hypotheses (tested, not assumed)

- **H1 (timing).** Downlink inter-arrival variability (`iat_std`) is higher in the 3 s before an onset than in matched
  control windows of the same call (at least 15 s away from any onset or episode). Test: call-level paired difference
  with a bootstrap CI.
- **H2 (beyond rate fluctuation).** At the primary operating point, the random forest warns more onsets with
  delivered warning >= 3 s than the traffic-change rule. Test: paired difference, five-draw mean.
- **H3 (RTP).** The RTP setting warns more onsets with delivered warning >= 3 s than the IP/UDP setting at the same
  validation-selected budget, on the same calls and folds. Test: paired difference RTP - IP/UDP, five-draw mean
  with CI. A difference whose CI includes 0 is reported as "no detectable added value", not as equivalence.

## 9. Run plan

0. Pilot (pipeline check, not a result): Meet, h = 1, draw 0, both settings, all methods.
1. IP/UDP main grid: 3 apps x h in {1, 3, 5} x 5 draws.
2. RTP main grid: the same.
3. Feature-family ablation (Meet, Teams), both settings.
4. Transfer Meet <-> Teams, IP/UDP.
5. Sensitivity, headline only: decoded label, `--wmax 5`, label shift 0 and +2.
6. Analysis without new training: H1, annotated timelines (feature window, decision, alarm, onset, confirmation) for
   selected warned onsets, missed onsets and false alarms, and the 16 onsets where label and network disagree.

Limitation stated in advance: the release has no per-call shaping schedules, so impairment start times are unknown,
and an alarm cannot be placed before or after the start of the network impairment.

## Deviations

1. **2026-11-12: added `telemetry_rf_d0`** (a telemetry baseline with no export delay), after run 0. Reason: the
   primary telemetry baseline sees labels up to row s - 1, while the traffic features include row s, so a gap between
   them could be attributed to that 1 s. The delay-0 version sees labels up to row s; it is optimistic, because the
   stats sample behind label s can arrive up to 0.5 s after the decision time. The two versions bracket the
   assumption. Both are privileged references; no primary endpoint, hypothesis, rule or other method changes.
   Run 0 numbers are not affected (they are scratch).
2. **2026-11-12: H1 control gap 15 s -> 5 s, with at least 5 control rows per call** (`30_h1_timing.py`). Reason:
   infeasibility, found on the first H1 run. Calls with an onset are short (median length 38 / 56 / 50 s for Meet /
   Teams / Webex; first onset at a median 20 / 34 / 23 s; episodes ~10 s, and 32% / 46% of Meet / Teams episodes
   last until the end of the call), so rows at least 15 s from every episode leave a usable control period in 0 / 3 / 0
   calls. The only H1 outcome seen before this change was that descriptive 3-call Teams value. The design stays
   within-call; a 5 s gap keeps the control rows clear of the 3 s pre-onset window. A 10 s gap is reported as a
   sensitivity run.
