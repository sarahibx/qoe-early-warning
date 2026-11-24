# Final-report experiments: results

Plans: [`FINAL_EXPERIMENTS_PROTOCOL.md`](FINAL_EXPERIMENTS_PROTOCOL.md) (each batch committed before it was run).
Primary setting unless stated: random forest, IP/UDP, h = 1 s, 10 FA/h, share of onsets warned >= 3 s; five-partition
mean; 95% CIs from the profile-level bootstrap (B = 2000) from T1 onward. Percentages are shares of onsets; "pts" are
percentage points. Tables: `v2/results/final/`. Provenance (commit, seeds, settings, wall-clock time) is in each
`*_meta.json` next to the results.

## Flags (results that contradict or qualify progress report 3)

1. **Per-onset precedence is not established (T5).** The event study shows that the *average* byte rate (Teams) and
   inter-arrival variability depart from their normal level several seconds before the frame rate. At the level of
   individual onsets, neither feature leaves the call's normal range before the frame rate more often than the
   reverse, in either application (all four primary tests: CI of P(traffic first) - P(fps first) includes 0). The
   report's sentence "the frame rate stays at baseline until 1 s before onset; the byte rate departs ... 6 s before"
   remains true of the averages but must not be read as a per-onset ordering.
2. **The time-shift negative control cannot be evaluated for Meet (T3b).** Every Meet call that contains an onset is
   37-38 s long and all Meet onsets lie between 15 and 34 s, so a +30 s shift removes every onset and a circular +30 s
   shift moves onsets by a median of 2 s. A post hoc half-length circular shift (about 14 s) passes. Teams passes the
   pre-registered versions. The shuffled-label control passes in both applications.
3. **Part of the Meet warning arrives after the frame rate has started to fall (T4).** 16.4% of Meet onsets are warned
   >= 3 s before the onset, but 11.1% >= 3 s before the first visible decline (frame rate below 90% of baseline).
   Teams: 12.4% vs 11.5%.
4. **Teams H1 depends on the cluster definition (T1).** The H1 interval for Teams includes 0 when calls are resampled
   in blocks of similar throughput ([-0.6, 9.4] ms); unchanged under the profile-level and recording-order bootstraps.

No result requires stopping the work: the negative controls show no signal from permuted labels, and every
conclusion of Tables 1-2 is unchanged under profile-level intervals.

## Batch 1

| Task | Status |
|---|---|
| T1 profile-level bootstrap | Done. Every conclusion unchanged; one stricter check moves (Teams H1). |
| T2 operating curve | Done. A nominal 1 FA/h budget cannot be met in 10-15 of 25 folds (see below); shares at 1.5-2.6 FA/h reached are stated with CIs. |
| T3 negative controls | Done. Shuffled labels pass; time shift passes for Teams, not evaluable for Meet (post hoc replacement passes). |

### T1. Cluster bootstrap

Within an application each impairment profile is used by exactly one call (Meet 299, Teams 289 evaluated calls, each
with its own profile), so the profile-level bootstrap is the call-level bootstrap with more resamples; the intervals
differ only by resampling noise. Two stricter definitions resample 30 blocks of about 10 calls: calls of similar
throughput (profile parameter f1), and calls recorded consecutively.

| App | Quantity | Estimate | Call-level (reported) | Profile-level | Similar-throughput clusters | Recording-order clusters |
|---|---|---|---|---|---|---|
| Meet | network model, IP/UDP | 16.4 | [9.0, 24.9] | [8.8, 24.9] | [10.3, 22.8] | [8.3, 26.7] |
| Meet | network model, RTP | 19.6 | [11.6, 30.0] | [11.2, 29.4] | [12.6, 27.7] | [12.2, 28.1] |
| Meet | receiver frame-rate history | 7.6 | [2.9, 14.0] | [2.7, 13.9] | [2.4, 12.9] | [3.2, 13.0] |
| Meet | traffic-change rule | 0.0 | [0.0, 0.0] | [0.0, 0.0] | [0.0, 0.0] | [0.0, 0.0] |
| Meet | random alarms | 1.3 | [0.0, 3.0] | [0.0, 3.2] | [0.0, 3.2] | [0.0, 3.0] |
| Meet | model − random alarms | 15.1 | [7.1, 23.8] | [6.9, 23.8] | [8.4, 21.7] | [6.8, 25.7] |
| Meet | H2: model − traffic rule (IP/UDP) | 16.4 | [9.0, 24.9] | [8.8, 24.9] | [10.3, 22.8] | [8.3, 26.7] |
| Meet | H2: model − traffic rule (RTP) | 19.6 | [11.6, 30.0] | [11.2, 29.4] | [12.6, 27.7] | [12.2, 28.1] |
| Meet | H3: RTP − IP/UDP | 3.1 | [-3.5, 10.0] | [-3.3, 10.0] | [-2.9, 10.0] | [-5.3, 10.9] |
| Meet | model − frame-rate history | 8.9 | [0.9, 17.1] | [0.6, 17.0] | [3.0, 13.9] | [0.5, 17.6] |
| Meet | H1: pre-onset − control inter-arrival std | 4.2 ms | [1.4, 6.8] | [1.4, 7.0] | [1.6, 6.9] | [1.8, 6.8] |
| Meet | transfer: in-app | 20.4 | [11.5, 30.8] | [11.2, 31.1] | [12.8, 28.4] | [9.4, 34.1] |
| Meet | transfer: cross-app | 3.1 | [0.9, 6.0] | [0.9, 6.0] | [1.2, 5.0] | [1.1, 5.9] |
| Meet | transfer − in-app | -17.3 | [-27.9, -8.4] | [-27.4, -8.2] | [-24.8, -10.3] | [-31.4, -6.0] |
| Teams | network model, IP/UDP | 12.4 | [7.9, 17.3] | [8.0, 17.4] | [7.5, 16.8] | [7.8, 17.1] |
| Teams | network model, RTP | 11.1 | [7.0, 15.8] | [7.0, 15.9] | [5.9, 15.3] | [6.4, 16.0] |
| Teams | receiver frame-rate history | 3.6 | [1.9, 5.7] | [1.8, 5.7] | [1.3, 6.0] | [1.7, 5.7] |
| Teams | traffic-change rule | 6.8 | [2.9, 11.0] | [2.9, 11.0] | [3.2, 10.2] | [3.3, 10.6] |
| Teams | random alarms | 1.2 | [0.5, 2.1] | [0.5, 2.1] | [0.4, 2.4] | [0.5, 2.0] |
| Teams | model − random alarms | 11.2 | [6.7, 16.2] | [6.7, 16.4] | [5.7, 16.1] | [6.4, 16.1] |
| Teams | H2: model − traffic rule (IP/UDP) | 5.6 | [-0.5, 11.7] | [-0.5, 11.9] | [-0.2, 11.4] | [-1.4, 11.9] |
| Teams | H2: model − traffic rule (RTP) | 4.2 | [-2.2, 11.1] | [-2.0, 11.2] | [-0.2, 8.2] | [-3.0, 11.0] |
| Teams | H3: RTP − IP/UDP | -1.4 | [-4.8, 2.3] | [-5.2, 2.5] | [-5.9, 2.8] | [-4.3, 2.1] |
| Teams | model − frame-rate history | 8.8 | [4.0, 13.5] | [4.2, 13.6] | [3.4, 13.3] | [4.7, 12.7] |
| Teams | H1: pre-onset − control inter-arrival std | 3.9 ms | [0.5, 7.7] | [0.2, 7.7] | **[-0.6, 9.4] changed** | [0.2, 7.7] |
| Teams | transfer: in-app | 12.4 | [8.3, 16.6] | [8.5, 16.8] | [7.7, 16.5] | [8.0, 16.8] |
| Teams | transfer: cross-app | 3.8 | [1.8, 6.2] | [1.8, 6.2] | [1.5, 6.3] | [1.8, 5.9] |
| Teams | transfer − in-app | -8.6 | [-13.0, -4.7] | [-13.2, -4.6] | [-12.7, -4.0] | [-13.5, -3.9] |

Checks: the B = 1000 call-level bootstrap reproduces every reported interval exactly, except H1, whose reported
interval resampled only the usable calls (here all evaluated calls are resampled; both are call-level). The transfer
experiment was re-run to save per-call results and reproduced `transfer.csv` exactly.

### T2. Operating curve

Figures: `t2_operating_curve_meet.png`, `t2_operating_curve_teams.png`; table: `t2_operating_curve.csv` (all methods,
h = 1, 3, 5, five budgets) and `t2_operating_curve_diffs.csv`. The 10 FA/h cells reproduce the main grid exactly.

**Low budgets are limited by the threshold grid.** The protocol's candidate thresholds end at the 99.95th percentile
of the validation scores; at a nominal 1 FA/h no candidate meets the budget in 10 (Meet) and 13 (Teams) of 25 folds,
and the highest candidate is used. For Meet the 1 and 2 FA/h rules therefore coincide. The lowest false-alarm rates
reached on test calls are 2.6 FA/h (Meet) and 1.5 FA/h (Teams).

h = 1 s, share warned >= 3 s [95% CI] at the FA/h reached on test calls:

| Validation budget | Meet: IP/UDP model | Meet: RTP model | Meet: traffic rule | Meet: random | Teams: IP/UDP model | Teams: RTP model | Teams: traffic rule | Teams: random |
|---|---|---|---|---|---|---|---|---|
| 1 FA/h | 6.2 [2.3, 10.7] at 2.6 | 8.4 [3.5, 14.4] at 2.3 | 0.0 at 3.5 | 1.3 at 4.3 | 5.3 [3.0, 7.9] at 1.5 | 3.9 [2.0, 6.5] at 2.2 | 3.8 [1.0, 6.9] at 2.5 | 0.6 at 3.3 |
| 2 FA/h | 6.2 [2.3, 10.7] at 2.6 | 8.4 [3.5, 14.4] at 2.3 | 0.0 at 3.5 | 1.3 at 4.3 | 6.5 [3.9, 9.5] at 2.4 | 4.8 [2.6, 7.5] at 3.4 | 3.9 [1.0, 7.2] at 2.9 | 0.6 at 3.3 |
| 5 FA/h | 12.4 [5.8, 19.6] at 6.2 | 14.7 [7.2, 23.3] at 5.9 | 0.0 at 3.9 | 1.3 at 4.3 | 9.4 [5.8, 13.4] at 5.0 | 8.9 [5.5, 13.3] at 6.4 | 5.0 [1.8, 8.4] at 4.6 | 1.1 at 5.5 |
| 10 FA/h | 16.4 [8.8, 24.9] at 9.9 | 19.6 [11.2, 29.4] at 9.3 | 0.0 at 3.9 | 1.3 at 5.1 | 12.4 [8.0, 17.4] at 8.2 | 11.1 [7.0, 15.9] at 7.6 | 6.8 [2.9, 11.0] at 8.1 | 1.2 at 6.0 |
| 20 FA/h | 24.0 [13.3, 35.7] at 15.5 | 26.7 [16.1, 38.7] at 17.1 | 0.0 at 6.4 | 1.8 at 7.7 | 17.4 [12.5, 22.9] at 15.9 | 22.4 [16.4, 29.3] at 15.0 | 8.8 [4.4, 13.7] at 14.8 | 2.4 at 13.6 |

- At the lowest operating point the IP/UDP model warns 6.2% of Meet onsets (2.6 FA/h) and 5.3% of Teams onsets
  (1.5 FA/h) at least 3 s ahead; both exceed random alarms (Meet +4.9 pts [0.4, 9.6]; Teams +4.7 [2.3, 7.3]).
- Against the traffic rule, the Meet advantage holds at every budget (+6.2 [2.3, 10.7] at the lowest); for Teams no
  budget gives an interval excluding 0 at h = 1 (H2 Teams remains not established across the curve).
- RTP - IP/UDP includes 0 at every low budget.
- At h = 3 and 5 s the low-budget shares fall to 3-5%; Meet model - random no longer excludes 0 there.

### T3. Negative controls (fa10, h = 1)

| Control | Meet | Teams | Verdict |
|---|---|---|---|
| Model (reference) | 16.4 [8.8, 24.9] | 12.4 [8.0, 17.4] | |
| Random alarms (reference) | 1.3 [0.0, 3.2] | 1.2 [0.5, 2.1] | |
| (a) Shuffled training labels | 0.0 [0.0, 0.0] | 1.5 [0.5, 2.7]; − random +0.3 [-1.1, 1.7] | pass, pass |
| (b) +30 s shift (onsets leaving the call dropped) | no onset remains | 1.8 [0.0, 4.4] on 33 onsets; random 0.6 | not evaluable, pass |
| (b) circular +30 s shift | 16.9 (invalid: median displacement 2 s) | 2.4 [0.9, 4.3]; random 0.9; diff +1.5 [-0.3, 3.5] | invalid, pass |
| (b3) circular half-length shift (post hoc) | 4.4 [1.0, 8.1]; random 0.9; diff +3.6 [-0.5, 7.6] | 3.6 [1.4, 6.0]; random 1.1; diff +2.6 [0.3, 5.1] | pass, narrow fail |

- Training on permuted labels gives chance-level warning in both applications: the pipeline does not create signal.
- Moving onsets away from their true times collapses the warned share from 12.4% to 1.8-3.6% in Teams and from 16.4%
  to 4.4% in Meet: the credited alarms are tied to the actual onset times. The small residual above chance in the
  half-length shift (Teams, CI just above 0) is expected, because the model's alarms concentrate in calls whose
  traffic is degraded, and those calls hold several onsets.
- A second post hoc control (onset lists permuted between test calls of the same length) was uninformative and is not
  used: within a test fold most Teams call lengths are unique (42 of 87 calls kept their own onsets) and Meet onset
  times differ by a median of only 5 s between calls.

## Batch 2

| Task | Status |
|---|---|
| T4 warning relative to the decline start | Done. |
| T5 per-onset precedence | Done. Precedence not established in any primary test (flag 1). Event study redrawn with B = 2000 (unchanged). |

### T4. Warning relative to the first deterioration

Visible deterioration before the onset (D = onset - decline start, frame rate below 90% of baseline):

| | Meet (45 onsets) | Teams (132 onsets) |
|---|---|---|
| D = 0 / 1 / 2 / 3 / 4 / 6 s | 15 / 9 / 9 / 8 / 3 / 1 | 84 / 29 / 7 / 6 / 6 / 0 |
| median D; share D >= 1 s; share D >= 3 s | 1 s; 67%; 27% | 0 s; 36%; 9% |
| walk-back stopped by a gap, startup or earlier episode | 8 | 14 |

Share of onsets warned, five-partition mean [95% CI]:

| Method | App | >= 3 s before onset | >= 0 s before decline | >= 1 s before decline | >= 3 s before decline |
|---|---|---|---|---|---|
| Network model, IP/UDP | Meet | 16.4 [8.8, 24.9] | 20.0 [11.6, 28.7] | 18.7 [10.6, 27.0] | 11.1 [5.0, 18.2] |
| Network model, IP/UDP + RTP | Meet | 19.6 [11.2, 29.4] | 25.8 [16.2, 36.8] | 19.1 [10.9, 28.6] | 13.3 [6.2, 22.0] |
| Random alarms | Meet | 1.3 | 1.3 | 1.3 | 0.9 |
| Network model, IP/UDP | Teams | 12.4 [8.0, 17.4] | 16.5 [11.8, 21.6] | 14.8 [10.4, 19.8] | 11.5 [7.3, 16.3] |
| Network model, IP/UDP + RTP | Teams | 11.1 [7.0, 15.9] | 16.4 [11.6, 22.1] | 14.8 [10.3, 20.2] | 9.2 [5.6, 13.6] |
| Traffic-change rule | Teams | 6.8 [2.9, 11.0] | 9.5 [4.9, 14.5] | 9.5 [4.9, 14.5] | 6.8 [2.9, 11.0] |
| Random alarms | Teams | 1.2 | 1.5 | 1.1 | 1.1 |

About two-thirds of the Meet warnings counted as >= 3 s ahead (11.1 of 16.4) also come >= 3 s before any visible
decline; in Teams almost all do (11.5 of 12.4), because Teams onsets are mostly abrupt (D = 0 for 64%). Measured
against the decline start, the model still warns 11% of onsets in both applications >= 3 s before the video visibly
degrades. (The ">= 0 s before decline" share exceeds the onset-based share because it also counts warnings of 1-3 s
before an onset that is preceded by a gradual decline.)

### T5. Per-onset precedence

Onsets with a usable control period: Meet 27 (23 calls), Teams 126 (85 calls). A sustained departure is a run of
out-of-range rows (outside the call's 5th-95th percentile control range) ending just before the onset.

| App | Feature | Mean lead (s) | Traffic first / fps first / tie | P(traffic first) − P(fps first) | Holm p |
|---|---|---|---|---|---|
| Meet | byte rate | +0.41 [-0.19, 1.04] | 22% / 22% / 56% | 0.00 [-0.27, 0.25] | 1.0 |
| Meet | inter-arrival std | +0.15 [-0.56, 0.91] | 22% / 33% / 44% | -0.11 [-0.42, 0.17] | 1.0 |
| Teams | byte rate | +0.13 [-0.35, 0.61] | 27% / 20% / 53% | +0.07 [-0.06, 0.21] | 1.0 |
| Teams | inter-arrival std | -0.34 [-0.84, 0.18] | 18% / 25% / 57% | -0.06 [-0.19, 0.07] | 1.0 |

- Median lead is 0 s in every cell. Before about half of the onsets neither traffic nor frame rate has left its normal
  range (ties); sustained departures of >= 1 s occur before 56% (Meet) and 39% (Teams) of onsets for the byte rate,
  37% / 31% for inter-arrival std and 48% / 37% for the frame rate itself.
- Secondary: "either feature" (the earlier of the two) precedes the frame rate in Teams, +0.15 [0.03, 0.29]; the
  first-exit version shows no precedence (Teams inter-arrival std leans the other way, mean lead -1.0 s [-1.9, -0.0]).
- **Reading.** The average pre-onset shift in traffic seen in the event study is real (the event-study bands with
  B = 2000 are unchanged: Teams byte rate from -6 s, inter-arrival std from -3 s; Meet -2 to -4 s), but it is a small
  shift spread over many onsets, not a per-onset departure that reliably precedes the frame rate. H1 as registered
  (pre-onset inter-arrival variability above control) stands; "the network moves first" in a per-onset sense is not
  supported.

## Batch 3

| Task | Status |
|---|---|
| T6 temporal baselines | Done (CUSUM and GRU). |
| T7 model families and settings | Done (no new training; settings table written). |

### T6. Temporal baselines (fa10, h = 1)

| App | Method | Share >= 3 s | Recall | FA/h reached | − random forest | − random |
|---|---|---|---|---|---|---|
| Meet | random forest | 16.4 [8.8, 24.9] | 27.6 | 9.9 | | +15.1 |
| Meet | CUSUM (byte drop, inter-arrival rise) | 0.0 [0.0, 0.0] | 0.9 | 9.5 | -16.4 [-24.9, -8.8] | -1.3 [-3.2, 0.0] |
| Meet | GRU over the last 11 s | 8.0 [3.9, 12.9] | 11.6 | 7.3 | -8.4 [-16.4, -1.0] | +6.7 [2.0, 11.8] |
| Teams | random forest | 12.4 [8.0, 17.4] | 16.7 | 8.2 | | +11.2 |
| Teams | CUSUM | 0.6 [0.0, 1.7] | 1.1 | 6.4 | -11.8 [-17.0, -7.1] | -0.6 [-1.7, 0.5] |
| Teams | GRU | 3.6 [2.0, 5.4] | 6.1 | 9.0 | -8.8 [-13.8, -4.4] | +2.4 [0.6, 4.3] |

- A change-point detector on the two traffic series is at chance level in both applications.
- The sequence model learns some signal (above chance in both) but is clearly worse than the random forest. Early
  stopping selected an early epoch in most folds (best epoch 1-7 in 40 of 50), so the GRU overfits the training
  calls quickly; no setting was changed after seeing this.
- Neither baseline beats the random forest. Within the tested families, a model that sees the raw 11 s sequence does
  not extract more warning than a random forest on per-second summary features; this is consistent with the limit
  lying in the signal, but does not prove it.

### T7. Model families (fa10, h = 1; settings fixed, never tuned)

| App | Setting | Model | Share >= 3 s | − random | H2: − traffic rule | H3: RTP − IP/UDP |
|---|---|---|---|---|---|---|
| Meet | IP/UDP | random forest | 16.4 [8.8, 24.9] | +15.1 [6.9, 23.8] | +16.4 [8.8, 24.9] | |
| Meet | IP/UDP | logistic regression | 8.9 [2.8, 16.5] | +7.6 [1.0, 15.2] | +8.9 [2.8, 16.5] | |
| Meet | IP/UDP | gradient boosting | 13.8 [6.5, 21.7] | +12.4 [5.0, 20.5] | +13.8 [6.5, 21.7] | |
| Meet | RTP | random forest | 19.6 [11.2, 29.4] | +18.2 [9.8, 27.8] | +19.6 [11.2, 29.4] | +3.1 [-3.3, 10.0] |
| Meet | RTP | logistic regression | 4.4 [0.8, 9.4] | +3.1 [-1.2, 8.3] | +4.4 [0.8, 9.4] | -4.4 [-10.2, 0.0] |
| Meet | RTP | gradient boosting | 20.9 [13.1, 29.5] | +19.6 [11.8, 28.2] | +20.9 [13.1, 29.5] | **+7.1 [0.5, 14.1]** |
| Teams | IP/UDP | random forest | 12.4 [8.0, 17.4] | +11.2 [6.7, 16.4] | +5.6 [-0.5, 11.9] | |
| Teams | IP/UDP | logistic regression | 7.4 [3.6, 11.5] | +6.2 [2.2, 10.4] | +0.6 [-2.9, 3.9] | |
| Teams | IP/UDP | gradient boosting | 10.8 [7.2, 14.8] | +9.5 [5.9, 13.7] | +3.9 [-1.8, 9.9] | |
| Teams | RTP | random forest | 11.1 [7.0, 15.9] | +9.8 [5.7, 14.8] | +4.2 [-2.0, 11.2] | -1.4 [-5.2, 2.5] |
| Teams | RTP | logistic regression | 7.7 [4.4, 11.8] | +6.5 [2.9, 10.8] | +0.9 [-3.3, 5.0] | +0.3 [-2.9, 3.8] |
| Teams | RTP | gradient boosting | 12.6 [9.0, 16.6] | +11.4 [7.5, 15.6] | **+5.8 [0.6, 11.4]** | +1.8 [-1.3, 5.1] |

- **Detection above chance** holds for all three families in both applications, except logistic regression with RTP
  features in Meet. **Meet H2** holds for all families and settings. **Teams H2** is not established for any family
  with IP/UDP features; with RTP features gradient boosting gives +5.8 [0.6, 11.4].
- **H3 depends on the family for Meet:** gradient boosting gains +7.1 pts [0.5, 14.1] from RTP headers, the random
  forest +3.1 [-3.3, 10.0], logistic regression -4.4 [-10.2, 0.0]. The registered H3 test (random forest) stays null;
  the paper should say that a gain from RTP is seen for one secondary model.
- The two tree ensembles are statistically indistinguishable (gradient boosting - random forest: Meet -2.7
  [-8.1, 2.2] IP/UDP, +1.3 [-3.6, 6.2] RTP; Teams -1.7 [-4.5, 0.7], +1.5 [-1.1, 4.0]); logistic regression is lower.

Settings (`t7_model_settings.csv`): random forest 200 trees, no depth limit, min 5 samples per leaf, min 2 per split,
sqrt(features) per split, bootstrap, balanced-subsample class weights, Gini, seed 0; logistic regression on
standardised features, L2 (l1_ratio 0), C = 1, lbfgs, 2000 iterations, balanced class weights; gradient boosting 150
iterations, learning rate 0.1, 31 leaves, no depth limit, min 20 samples per leaf, no L2 penalty, no early stopping,
balanced class weights, seed 0.

## Batch 4

| Task | Status |
|---|---|
| T8 error analysis | Done, with one post hoc check (labelled). |
| T9 stratification by impairment type | Partly done: categorical impairment types do not exist in vcaml (confirmed from the paper); stratification by the continuous profile parameters done. |

### T8. Error analysis (five partitions; onset-partition pairs)

Onsets: warned >= 3 s 16.4% / late 11.1% / missed 72.4% (Meet); 12.4% / 4.2% / 83.3% (Teams).

| Attribute (mean) | Meet warned | Meet missed | Warned − missed [CI] | Teams warned | Teams missed | Warned − missed [CI] |
|---|---|---|---|---|---|---|
| depth (min fps / baseline) | 0.17 | 0.26 | **-0.09 [-0.19, -0.00]** | 0.08 | 0.13 | -0.04 [-0.11, 0.03] |
| episode duration (s) | 13.4 | 10.2 | +3.2 [-0.1, 7.0] | 4.9 | 9.0 | **-4.1 [-5.9, -2.4]** |
| baseline fps | 18.2 | 19.5 | -1.3 [-5.0, 1.8] | 17.3 | 16.8 | +0.5 [-1.5, 2.5] |
| byte change before onset | -31% | -20% | **-10 pts [-18, -4]** | -13% | -10% | -2 pts [-11, 6] |
| inter-arrival std change before onset | +50% | +60% | -9 pts [-69, 31] | +75% | +45% | +30 pts [-31, 102] |
| profile throughput mean (kbps) | 3970 | 3329 | +641 [-1282, 2744] | 1009 | 1186 | -177 [-984, 990] |
| profile throughput variability (sd / mean) | 0.24 | 0.34 | **-0.10 [-0.18, -0.02]** | 0.48 | 0.51 | -0.03 [-0.16, 0.11] |
| profile latency (ms) | 328 | 240 | +88 [-25, 208] | 163 | 229 | -66 [-143, 27] |

- **Meet:** warned onsets are deeper, are preceded by a larger byte-rate drop (-31% vs -20%), and occur under less
  variable throughput. Missed Meet onsets are shallower and come out of noisier traffic.
- **Teams:** warned onsets are shorter episodes (4.9 vs 9.0 s); no traffic attribute separates warned from missed.
  Many Teams onsets are complete freezes (median depth 0).
- **False alarms** (Meet 20.4, Teams 26.2 per partition): 79% (Meet) and 52% (Teams) occur in calls that never have an
  onset; 12% / 19% fall shortly before an onset they did not get credit for; 5% (Teams) follow an episode. They are
  triggered by byte-rate drops: the byte rate at a false alarm is 18% (Meet) and 14% (Teams) below its recent median,
  against 21-24% above at other seconds (difference -39 pts [-44, -34] and -37 pts [-66, -21]).
- **Post hoc** (`51_fa_followup.py`, decided after viewing the examples): 58% [42, 74] of Meet and 27% [15, 40] of
  Teams false alarms are followed within 2-11 s by a frame-rate drop of >= 40% for >= 2 s that the onset rule does not
  count (for example because the baseline is below 10 fps), against 12% and 14% of ordinary seconds. Many false alarms
  therefore anticipate real but uncounted degradations; the reported false-alarm rates are conservative.
- Example timelines (Teams, chosen at random with seed 7): `t8_example_warned.png` (alarm 7 s before a collapse during
  a partial recovery), `t8_example_missed.png` (a 2 s dip with no traffic signature), `t8_example_false_alarm.png`
  (alarm 12 s before a freeze that the onset rule ignores because the baseline is under 10 fps).

### T9. Impairment parameters

vcaml generates in-lab conditions from M-Lab NDT speed-test traces (throughput drawn each second from a normal
distribution with the trace's mean and variance; latency and loss follow the trace); the paper defines no categorical
impairment types such as gradual or abrupt. Stratification by tertiles of the per-call parameters (random forest,
IP/UDP; exploratory, 16 contrasts, no correction), share warned >= 3 s:

- **Teams:** onsets under low latency (< 55 ms) and low latency variability are warned more often: 21.4% vs 8.9%
  (high - low latency -12.5 pts [-24.5, -0.3]) and 23.0% vs 7.7% (high - low variability -15.3 [-26.7, -4.3]).
  Throughput level and variability show no difference.
- **Meet:** no contrast excludes 0 (with 13-17 onsets per tertile); the largest is throughput variability (low 28.0%
  vs high 11.8%, -16.2 [-34.4, 5.4]), matching the T8 finding.
- Pooled regression (both apps): no parameter has an odds ratio that excludes 1.

Table: `results/final/t9_stratification/onset_predictability.csv`.

## Batch 5

| Task | Status |
|---|---|
| T10 labelled target calls for transfer | Done. |
| T11 second-dataset check of the observation limit | Blocked at the time; run in Round 2 as R2 (public data, new analysis). |

### T10. How many labelled target calls does transfer need? (fa10, h = 1, 20 draws per point)

Share of target onsets warned >= 3 s / false alarms per hour reached on target test calls (mean of 20 draws; 10th-90th
percentile in `t10_transfer_labels.csv`; figure `t10_transfer_labels.png`):

| Labelled target calls | Meet: recalibrate | Meet: augment | Teams: recalibrate | Teams: augment |
|---|---|---|---|---|
| 0 (transfer) | 3.1% / 2.9 | | 3.8% / 2.5 | |
| 5 | 22.9% / 41.3 | 30.2% / 67.3 | 15.3% / 21.6 | 6.9% / 12.0 |
| 10 | 14.6% / 16.6 | 14.4% / 20.4 | 11.7% / 15.2 | 2.7% / 3.7 |
| 20 | 13.7% / 12.9 | 12.3% / 9.4 | 8.4% / 9.1 | 1.7% / 2.0 |
| 40 | 8.2% / 8.6 | 9.2% / 4.0 | 7.5% / 7.4 | 2.8% / 2.8 |
| in-app reference | 20.4% / 9.3 | | 12.4% / 9.8 | |

- **A handful of labelled calls does not fix transfer.** With 5-10 labelled calls the threshold is set far too low:
  the budget is exceeded two- to six-fold on test calls, so the higher warned shares are bought with false alarms.
  The reason is structural: 5 calls hold only a few minutes of monitored time, where a single false alarm already
  exceeds 10 FA/h, and the budget rule then falls back to the lowest threshold with no validation false alarm.
- **Recalibration needs about 20 (Teams) to 40 (Meet) labelled target calls to respect the budget**, and then warns
  8.4% / 7.5% (Teams) and 8.2% (Meet) of onsets, which is about the level reached with all labelled target calls
  (8.0% / 11.1%, progress report 3) and still below in-app training (12.4% / 20.4%).
- **Adding the labelled calls to training ("augment") does not help.** Its threshold is set on calls the model has
  just been trained on, so it is too conservative from about 20 calls on (Teams 1.7-2.8% at 2-3 FA/h); this
  in-sample threshold is a limitation of the registered design, reported as such.
- Implication: practical transfer needs a threshold that does not depend on a few labels, for example one set from
  the target application's alarm rate on unlabelled traffic (proposed as a next step).

## Reproducibility package (T12)

- One command: `v2/reproduce_final.sh` regenerates every table and figure of progress report 3 and of these
  experiments from the raw in-lab release (caches are built from the raw files on first use).
- Fixed seeds everywhere; the five fold assignments of the main grid (all three applications) and of the transfer
  experiment are saved in `results/final/folds.csv` (the Webex rebuild reproduces the main-grid test order exactly;
  Meet and Teams are verified per call by the score store).
- `results/final/runs.json`: 248 runs with commit hash, dirty flag, command line, seeds, model settings and wall-clock
  time where recorded; per-run timings in `results/main/timings.csv` and `results/final/scores/timings.csv`.
- `results/final/README.md`: one CSV per table, the figures, and every protocol change marked pre-registered or post
  hoc.
- The unit tests pass (91 tests; 92 after R6).

# Round 2

Plans: `FINAL_EXPERIMENTS_PROTOCOL.md`, section "Round 2" (committed before each analysis was run).

## Flags (Round 2)

1. **A true 1 FA/h budget cannot be resolved with this much validation data (R1).** A validation fold holds 0.41 h
   (Meet) or 0.64 h (Teams) of monitored time, so one validation false alarm already counts as 2.4 or 1.6 FA/h. In
   Meet neither 1 nor 2 FA/h can be met in 10 of 25 folds; in Teams 1 FA/h cannot be met in 8 of 25 folds.
2. **Label-free calibration recovers much of the transfer loss (R3).** Setting the threshold from the alarm rate on
   unlabelled target calls raises transfer from 3.1% to 11.6% (Meet) and from 3.8% to 8.0% (Teams) of onsets warned
   >= 3 s, at 11.7 and 8.2 FA/h; neither is significantly below in-application training. New, positive result.
3. **The 10 fps baseline floor inflates false alarms only modestly (R7).** Lowering it to 5 fps lowers the IP/UDP
   model's false-alarm rate by 1.0 FA/h in Meet (CI reaches 0) and 1.7 FA/h in Teams [0.7, 2.9]; 13% / 19% of former
   false alarms become credited warnings. The post hoc 58% / 27% of T8 overstated the effect: most of those later
   drops do not meet the full onset rule.
4. **On a second, public dataset the network reacts to a capacity drop about 1 s before video quality does (R2).**
   Queuing delay rises 0.18 s after the drop and video quality falls after 1.38 s. The delay time reproduces the
   earlier preliminary figure (0.18 s), but the receive-rate and quality times differ from it (0.42 s and 0.60 s
   there). Those preliminary numbers came from 7 drops and are replaced by these.
5. **The clean-checkout reproduction found one non-deterministic step (R6).** RTP features of two Teams calls
   depended on Python's per-process string hashing in the last bits. The fix moved only the Teams RTP
   logistic-regression baseline (by at most 0.6 points). No quoted number and no registered test changes. Every
   other output reproduces bit for bit.

## R1. Threshold grid at low budgets: done

Extended grid used only where the protocol grid failed; unreachable folds issue no alarm. 10 and 20 FA/h reproduce
T2 exactly (asserted). Folds where the budget is not reachable (of 25; model IP/UDP / model RTP / traffic rule /
random):

| | 1 FA/h | 2 FA/h | 5 FA/h |
|---|---|---|---|
| Meet | 10 / 11 / 25 / 24 | 10 / 11 / 25 / 24 | 0 / 0 / 0 / 0 |
| Teams | 8 / 13 / 20 / 23 | 0 / 0 / 7 / 0 | 0 / 0 / 1 / 0 |

h = 1 s, share warned >= 3 s [95% CI] at the FA/h reached on test calls (`r1_operating_curve.csv`, fig1):

| Budget | Meet IP/UDP | Meet RTP | Meet traffic | Meet random | Teams IP/UDP | Teams RTP | Teams traffic | Teams random |
|---|---|---|---|---|---|---|---|---|
| 1 FA/h | 4.4 [1.1, 8.4] at 1.5 | 4.9 [1.9, 8.6] at 1.7 | 0.0 at 0.0 | 0.0 at 0.1 | 2.9 [1.3, 4.6] at 1.1 | 2.0 [0.9, 3.3] at 1.4 | 0.6 at 0.9 | 0.0 at 0.1 |
| 2 FA/h | same as 1 FA/h | same | same | same | 6.4 [3.8, 9.4] at 2.4 | 4.4 [2.4, 6.9] at 3.4 | 3.2 [0.8, 6.0] at 2.6 | 0.6 at 1.8 |
| 5 FA/h | 12.4 [5.8, 19.6] at 6.2 | 14.7 [7.2, 23.3] at 5.9 | 0.0 at 3.9 | 1.3 at 4.3 | 9.4 [5.8, 13.4] at 5.0 | 8.9 [5.5, 13.3] at 6.4 | 5.0 [1.8, 8.4] at 4.6 | 1.1 at 5.5 |

- **Statement for the paper.** At about 1.5 FA/h the model warns 4.4% [1.1, 8.4] of Meet onsets, and at 1.1 FA/h
  2.9% [1.3, 4.6] of Teams onsets, >= 3 s ahead; at 2.4 FA/h it warns 6.4% [3.8, 9.4] of Teams onsets. All exceed
  random alarms (Meet +4.4 [1.1, 8.4]; Teams +2.9 [1.3, 4.6] at 1 FA/h and +5.8 [3.0, 8.8] at 2 FA/h). A budget of
  1 FA/h (2 FA/h for Meet) cannot be verified on a validation set of under one hour; deployment at these rates needs
  several hours of validation traffic.
- Over the folds where the budget was reachable only, the shares are 7.4% (Meet) and 4.2% (Teams) at 1 FA/h.

## R3. Label-free threshold calibration for transfer: done

The source-threshold condition reproduces the transfer experiment exactly (asserted). Target alarm rate = the source
model's alarm rate on its validation calls at the fa10 threshold (median 14.6/h with Meet as source, 13.0/h with
Teams as source).

| Target | Condition | Share >= 3 s | FA/h reached | − transfer | − in-app |
|---|---|---|---|---|---|
| Meet | in-app training | 20.4 [11.2, 31.1] | 9.3 | | |
| Meet | transfer, source threshold | 3.1 [0.9, 6.0] | 2.9 | | |
| Meet | **label-free, matched rate, all unlabelled calls** | **11.6 [5.5, 18.3]** | 11.7 | **+8.4 [4.2, 13.2]** | -8.9 [-20.0, 1.5] |
| Meet | label-free, 10 alarms/h | 7.6 [2.8, 13.2] | 7.4 | +4.4 [1.6, 7.8] | -12.9 [-23.5, -3.2] |
| Teams | in-app training | 12.4 [8.5, 16.8] | 9.8 | | |
| Teams | transfer, source threshold | 3.8 [1.8, 6.2] | 2.5 | | |
| Teams | **label-free, matched rate, all unlabelled calls** | **8.0 [5.0, 11.6]** | 8.2 | **+4.2 [2.5, 6.3]** | -4.4 [-9.1, 0.3] |
| Teams | label-free, 10 alarms/h | 7.0 [3.9, 10.6] | 6.3 | +3.2 [1.2, 5.4] | -5.5 [-10.1, -1.0] |

Unlabelled target calls needed (matched rate; mean of 20 draws, share / FA/h): Meet 5: 16.9% / 26.8; 10: 11.2% /
15.2; 20: 11.9% / 12.9; 40: 11.9% / 11.9. Teams 5: 14.5% / 22.0; 10: 11.3% / 14.5; 20: 8.1% / 8.9; 40: 8.8% / 9.2
(`r3_labelfree_subsets.csv`, fig6).

- Label-free calibration matches labelled recalibration (T10: 8.2-13.7% with 20-40 labelled calls; 11.1% / 8.0%
  with all labelled target calls) without any target label, and comes within the budget from about 20 (Teams) to 40
  (Meet) unlabelled calls, the same numbers as with labels. Unlabelled traffic is free, so labels are not needed for
  the threshold.
- The remaining gap to in-app training (Meet -8.9, Teams -4.4 pts; CIs include 0) is the ranking loss of a model
  trained on the other application.

## R4. History length: done

| App | History | Features | Share >= 3 s | − 11 s | Recall − 11 s | FA/h |
|---|---|---|---|---|---|---|
| Meet | 5 s | 32 | 15.6 [7.3, 24.6] | -0.9 [-6.3, 4.0] | +0.9 [-5.9, 8.0] | 9.1 |
| Meet | 11 s (main) | 32 | 16.4 [8.8, 24.9] | | | 9.9 |
| Meet | 20 s | 40 | 15.6 [8.0, 24.4] | -0.9 [-6.4, 4.5] | +1.3 [-6.4, 8.2] | 11.5 |
| Teams | 5 s | 32 | 12.3 [8.1, 16.9] | -0.2 [-2.4, 2.2] | -0.2 [-2.2, 1.7] | 9.7 |
| Teams | 11 s (main) | 32 | 12.4 [8.0, 17.4] | | | 8.2 |
| Teams | 20 s | 40 | 9.7 [6.2, 13.3] | -2.7 [-5.8, 0.1] | **-5.2 [-8.6, -2.1]** | 8.2 |

The 11 s rebuild reproduces the main grid exactly. A 5 s history changes nothing; 20 s does not help and lowers
Teams recall. The warning signal sits in the last few seconds.

## R7. Baseline floor of the onset rule: done

Re-scoring of the stored scores and fa10 thresholds; h = 1 (`r7_baseline_floor.csv`):

| App | Definition | Onsets (calls) | Model IP/UDP share >= 3 s | FA/h | FA/h − original | Former FAs now warnings |
|---|---|---|---|---|---|---|
| Meet | original, 10 fps floor | 45 (37) | 16.4 [8.8, 24.9] | 9.9 | | |
| Meet | 5 fps floor | 64 (50) | 15.6 [9.0, 22.4] | 8.9 | -1.0 [-2.3, 0.0] | 2.6 of 20.4 per partition (13%) |
| Meet | no floor | 93 (66) | 10.8 [6.1, 16.3] | 9.1 | -0.8 [-2.1, 0.2] | 2.6 (13%) |
| Teams | original, 10 fps floor | 132 (87) | 12.4 [8.0, 17.4] | 8.2 | | |
| Teams | 5 fps floor | 175 (109) | 10.7 [7.3, 14.5] | 6.5 | **-1.7 [-2.9, -0.7]** | 5.0 of 26.2 (19%) |
| Teams | no floor | 200 (113) | 9.9 [6.9, 13.3] | 6.2 | **-2.0 [-3.4, -0.9]** | 6.2 (24%) |

**One sentence:** the 10 fps floor inflates the false-alarm rate modestly, by about 1-2 FA/h (10-20%; significant for
Teams, borderline for Meet), while the extra low-baseline onsets are warned less often than the original ones, so the
headline warned shares are not understated by the floor. RTP model: Teams -0.6 [-1.4, -0.1] FA/h, Meet no change.

## R2. Observation limit on the public MMSys 2024 emulated data: done

Uniform random sample of 600 of the 9,405 emulated calls (seed 2024; registered deviation, list in
`r2_mmsys/r2_mmsys_sample.csv`), 20.6 h of calls, all files readable. 26 calls (4.3%) contain step drops, 128 drops
in all (2-6 per call); most calls have constant or slowly stepping capacity. Median capacity 1,177 kbps before and
228 kbps after a drop (after/before ratio 0.10-0.50, median 0.21). Times from the drop, each condition held for
>= 180 ms, median with call-level 95% CI (`r2_mmsys_summary.csv`):

| Signal | Drops | Median time | Within 1 s | Within 3 s | Not reached in 10 s | Placebo median (within 1 s) |
|---|---|---|---|---|---|---|
| Delay rise (>= +50 ms) | 128 | **0.18 s [0.12, 0.18]** | 90% | 95% | 2% | 7.9 s [6.1, 9.3] (5%) |
| Receive-rate fall (< 70%) | 128 | **0.12 s [0.12, 0.21]** | 70% | 84% | 8% | not reached (6%) |
| Video-quality drop (>= 0.5) | 125 | **1.38 s [1.14, 1.80]** | 30% | 73% | 14% | not reached (6%) |

Placebo points: 528 calls (32 with enough quality values).

- **The detectors are specific.** At points 10 s or more from any capacity change they fire within 1 s in only 5-6%
  of calls, compared with 70-90% after a drop. The post-drop times are therefore reactions, not noise.
- **The network signal comes first, by about 1 s.** Delay and receive rate react within two to three 60 ms steps.
  Video quality follows a median of 1.08 s after the delay rise (interquartile range 0.54-1.71 s, 108 drops where
  both were reached). The delay rise leads the quality drop by >= 3 s in 14% of these drops. This lead was computed
  after the registered statistics, so it is descriptive.
- **Sensitivity (descriptive).** Using only the first drop of each call (26 drops) gives 0.18 s (delay), 0.30 s
  (receive rate) and 1.50 s (quality).
- **Relation to the in-lab results.** This data has a different outcome measure (the dataset's video-quality score,
  not received frame rate), sender and emulator. Even so, the same ordering holds: a passive observer sees the
  capacity loss about a second before the quality loss, and only rarely 3 s or more before it. This agrees with the
  12-16% of in-lab onsets warned >= 3 s and with the loss of recall from h = 1 to h = 5. The earlier preliminary
  figures (7 drops, data not public: 0.18 / 0.42 / 0.60 s) are superseded by these.
- **Limits.** The sample covers 6% of the calls, and the drops come from 26 calls, so the CIs reflect 26
  independent units. The drops are emulated step changes, so gradual capacity loss is not covered.

## R5. Publication figures: done

`v2/59_figures.py` writes vector PDFs (with PNG previews) to `results/final/figures/`; `FIGURES.md` there maps each
figure to the claim it supports and its source table. Fixed palette order (blue, orange, aqua; neutral gray for
chance), marker and line style as secondary encoding, embedded fonts. Included in `reproduce_final.sh`.

| Figure | Content |
|---|---|
| fig1_operating_curve | warned share against realised FA/h, both apps, four methods; R1 unreachable cells marked |
| fig2_event_study | frame rate, byte rate and inter-arrival std around onsets, profile-level CI bands |
| fig3_decline_start | visible decline before onsets; warned shares relative to onset and decline |
| fig4_timelines | three randomly drawn annotated timelines (warned, missed, false alarm) |
| fig5_temporal_baselines | random forest vs GRU vs CUSUM vs random |
| fig6_transfer_calibration | transfer: labelled recalibration vs label-free calibration |

## R6. Clean-checkout reproduction: done

`reproduce_final.sh` was run from a fresh clone, with feature caches rebuilt from the raw in-lab release and the
manifest rebuilt from the raw files (893 calls, identical to the existing one). The comparison is against the
committed results. Wall-clock time was about 7 h: main grid 3.5 h, everything else 3.3 h, R2 0.4 h.

| Output | Outcome |
|---|---|
| Main grid, IP/UDP setting (3 apps x 5 draws) and RTP setting for Meet and Webex | bit-identical |
| Main grid, RTP setting, Teams | identical except the logistic-regression baseline (see below) |
| Pre-onset state, event study, timelines, multiplicity, ablation, transfer, matched FA, recalibration, sensitivity | bit-identical |
| Score store | 30 / 30 runs reproduce the main grid per call |
| T1-T10, R1, R3, R4, R7 | bit-identical, except T7 recall and FA/h of Teams RTP logistic regression |
| R2 (calls re-read from the public archives) | bit-identical (drops, summary, sample) |
| Figures | PNG identical; PDF identical apart from the embedded creation date, now omitted |
| Fold assignments (`folds.csv`) | identical |

- **Non-determinism found and fixed.** Frames of several video SSRCs in the same second were gathered in Python set
  order. That order follows per-process string hashing, so the per-second frame-gap means of two Teams calls differed
  by <= 1.5e-15 between runs. Tree models were unaffected; logistic regression on standardised RTP features was not.
  The SSRCs are now iterated in sorted order. A unit test runs the feature code under six hash seeds; it fails on
  the old code (5 distinct outputs) and passes on the new code.
- **Effect on results.** Teams RTP logistic regression only, at most 0.6 points in a warned share (h = 3 s, fa10:
  8.6% -> 9.2%; h = 1 s: share >= 3 s unchanged at 7.7%, recall 12.6% -> 12.3%, FA/h 8.4 -> 8.2). No number quoted in
  the reports changes. No registered test changes, because all of them use the random forest. In 5 of the secondary
  logistic-regression comparisons in `settings_pairwise.csv`, a CI bound moves across or onto 0. Examples: RTP minus
  IP/UDP, share >= 5 s at fa10, lower bound -0.3 -> 0.0 points; precision minus the telemetry forest at fa10, lower
  bound +0.3 -> -0.05 points. None is reported. The committed files were replaced by the deterministic versions.
- **Independent confirmation of the fix.** The affected outputs were regenerated a second time in the working
  repository with its own, separately built feature cache. All 38 files are byte-identical to the clean-checkout
  outputs.
- **Also fixed.** One step of `reproduce_final.sh` lacked its data arguments (matched-FA curves). The R2 step needs
  internet access; one transient connection timeout was retried.
- Unit tests: 92 pass. Tag: `final-results`.

# Round 3

Plans: `FINAL_EXPERIMENTS_PROTOCOL.md`, section "Round 3" (commit d2a4082, before any Round 3 analysis was run).

## Flags (Round 3)

1. **A privileged receiver does little better than the network observer (S1).** With 22 WebRTC receiver statistics
   (jitter buffer, loss, NACK/PLI, freezes, resolution, QP, decode and processing times), the random forest warns
   22.2% of Meet and 10.2% of Teams onsets >= 3 s ahead, against 16.4% and 12.4% for IP/UDP features; neither
   difference is significant. The limit therefore lies in the phenomenon, not in the passive vantage point.
2. **The registered adaptation hypotheses are rejected in the opposite direction (S2).** Meet never lowered resolution
   before an onset, while Teams did in 32% of onsets. Meet held resolution through the onset in 98% of onsets, Teams
   in 61%. The mechanism (descriptive): Meet degrades by lowering the frame rate, so its onsets are gradual; Teams
   holds the frame rate and cuts bytes per frame until the frame rate collapses, so its onsets are abrupt.
3. **Validation labels are not needed (S3).** A threshold set from the training calls' out-of-bag scores, with no
   validation calls at all, matches the labelled threshold: Meet +3.6 points [-0.4, 7.4] at +1.2 FA/h [-0.6, 2.9];
   Teams +0.5 [-0.7, 1.7] at +0.5 FA/h [-0.5, 1.6].

## S1. Receiver-statistics observer (privileged): done

Same calls, folds (asserted equal to the score store), targets and fa10 rule; 1 s reporting delay; h = 1
(`s1_receiver_stats.csv`).

| App | Model (inputs) | Share >= 3 s | Recall | FA/h | Share − IP/UDP model |
|---|---|---|---|---|---|
| Meet | IP/UDP model (32) | 16.4 [8.8, 24.9] | 27.6 | 9.9 | |
| Meet | **A: receiver statistics (42)** | **22.2 [12.5, 33.2]** | 27.6 | 8.7 | +5.8 [-2.1, 14.4] |
| Meet | B: statistics + IP/UDP (74) | 25.3 [14.4, 38.1] | 38.7 | 7.5 | **+8.9 [2.0, 15.8]** |
| Meet | frame-rate history (12) | 7.6 [2.7, 13.9] | 13.3 | 9.5 | |
| Meet | C: statistics + frame-rate history (54) | 24.9 [13.8, 37.1] | 33.8 | 9.7 | |
| Teams | IP/UDP model (32) | 12.4 [8.0, 17.4] | 16.7 | 8.2 | |
| Teams | **A: receiver statistics (42)** | **10.2 [6.1, 14.5]** | 16.5 | 9.3 | -2.3 [-7.4, 2.4] |
| Teams | B: statistics + IP/UDP (74) | 10.6 [6.9, 14.5] | 16.5 | 7.7 | -1.8 [-6.0, 1.9] |
| Teams | frame-rate history (12) | 3.6 [1.8, 5.7] | 6.7 | 8.5 | |
| Teams | C: statistics + frame-rate history (54) | 10.6 [7.0, 14.5] | 15.6 | 8.8 | |

- **How much warning a privileged receiver gets.** At most about a quarter of Meet onsets and a tenth of Teams onsets
  >= 3 s ahead at about 10 FA/h. Receiver statistics alone do not beat the passive observer in either application.
  Combined with IP/UDP features they add 8.9 points in Meet (recall +11.1 [3.0, 20.0]) and nothing in Teams (B - A:
  Meet +3.1 [-3.1, 9.0], Teams +0.5 [-2.9, 3.5]).
- The receiver statistics carry information that the frame-rate history lacks (C - frame-rate history: Meet +17.3
  [6.3, 29.2], Teams +7.0 [3.4, 10.9]). Still, the full privileged receiver reaches the same level as the network
  model.
- Statistics present for every readable call; three late-starting series (QP, frame width and height) were aligned on
  their last samples, as registered.

## S2. Application adaptation around onsets: done

Receiver view of the remote sender, every onset (Meet 45 in 37 calls, Teams 132 in 87 calls); reference = median of
seconds -15 to -6; `s2_adaptation_tests.csv`, fig7.

| Test | Meet | Teams | Meet − Teams | Registered hypothesis |
|---|---|---|---|---|
| (a) frame height lowered in -5..-1 | 0.0% [0.0, 0.0] | 31.8% [23.8, 40.0] | -31.8 [-40.0, -23.8] | Meet more often: **rejected, opposite** |
| (b) bit rate <= 70% of reference in -3..-1 | 53.3% [40.9, 65.9] | 38.6% [30.0, 46.9] | +14.7 [-0.7, 29.3] | Meet more often: not shown |
| (c) frame height held through 0..+2 | 97.7% [92.2, 100] | 60.8% [52.1, 69.8] | +37.0 [27.0, 46.3] | Teams more often: **rejected, opposite** |

- **Median trajectories** (signal / pre-onset level, -3 / -1 / 0 / +2 s):
  - Meet: frame rate 0.80 / 0.65 / 0.45 / 0.45, bit rate 0.79 / 0.63 / 0.52 / 0.42, bytes per frame 1.00 / 1.01 /
    1.16 / 1.03, resolution unchanged.
  - Teams: frame rate 1.00 / 1.00 / 0.39 / 0.45, bit rate 0.83 / 0.77 / 0.50 / 0.58, bytes per frame 0.79 / 0.67 /
    1.00 / 0.80. The share of onsets below their pre-onset resolution rises from about 5% at -11 s to 32% at the
    onset (fig7).
- **Mechanism (descriptive, not registered).**
  - Meet's encoder answers falling capacity with fewer frames of unchanged size and resolution. The frame rate is
    its adaptation variable, so the frame rate declines gradually and the onset is the end of a visible slide
    (T4: 67% of Meet onsets have a visible decline).
  - Teams keeps the frame rate and cuts bytes per frame, and in a third of onsets the resolution, from several
    seconds before. When this is not enough, frames stop arriving and the frame rate collapses in one step (T4: 64%
    abrupt).
  - Teams' early bit-rate and frame-size reduction is the traffic signature the passive observer sees (fig2: byte
    rate departs about 6 s before Teams onsets). Its abrupt end is why so few Teams onsets can be warned >= 3 s
    ahead.
- Secondary (registered): the pattern holds within both T4 classes. Abrupt onsets: (a) Meet 0% vs Teams 33%,
  (c) 100% vs 59%. Gradual onsets: (a) 0% vs 29%, (c) 97% vs 65%. A frame-height drop anywhere in -15..+10 occurs
  in 2% of Meet and 45% of Teams onsets (Teams median first drop at -9 s).

## S3. Label-free calibration within an application: done

Score-store models (asserted identical after refitting with out-of-bag estimation); the labelled condition reproduces
the score store (asserted). Test-call share >= 3 s and FA/h, differences to the labelled fa10 threshold
(`s3_labelfree_inapp.csv`):

| App | Threshold | Labels needed | Share >= 3 s | FA/h | Share − labelled | FA/h − labelled |
|---|---|---|---|---|---|---|
| Meet | labelled fa10 | validation labels | 16.4 [8.8, 24.9] | 9.9 | | |
| Meet | label-free, 10 alarms/h | none on validation | 12.4 [5.7, 20.0] | 5.1 | -4.0 [-7.3, -0.9] | -4.8 [-6.8, -2.8] |
| Meet | label-free, training-set rate | none on validation | 21.8 [12.0, 32.4] | 11.9 | +5.3 [2.1, 8.9] | +2.0 [0.7, 3.5] |
| Meet | out-of-bag training threshold | no validation calls | 20.0 [10.9, 30.0] | 11.1 | +3.6 [-0.4, 7.4] | +1.2 [-0.6, 2.9] |
| Teams | labelled fa10 | validation labels | 12.4 [8.0, 17.4] | 8.2 | | |
| Teams | label-free, 10 alarms/h | none on validation | 9.8 [6.1, 14.2] | 4.9 | -2.6 [-4.6, -0.9] | -3.2 [-4.4, -2.1] |
| Teams | label-free, training-set rate | none on validation | 14.4 [9.8, 19.5] | 12.2 | +2.0 [0.2, 3.9] | +4.0 [2.9, 5.4] |
| Teams | out-of-bag training threshold | no validation calls | 12.9 [8.4, 18.0] | 8.7 | +0.5 [-0.7, 1.7] | +0.5 [-0.5, 1.6] |

- **Ten alarms per hour is conservative:** the rate counts every alarm, and only about half of them are false, so
  false alarms fall to about 5/h and the warned share drops by 3-4 points.
- **The training-set alarm rate** (median 19.5/h Meet, 19.9/h Teams) **overshoots the budget slightly** (12 FA/h):
  more warnings, more false alarms; the same trade-off as moving along the operating curve.
- **The out-of-bag training threshold matches the labelled one** with no validation calls. Within an application,
  an operator needs no labels beyond the training set, and no separate validation set.
- **Unlabelled calls needed** (subsets, 20 draws, share / FA/h): with 5 calls the rate cannot be resolved (one
  alarm in 5 short calls already exceeds 10/h) and FA/h overshoots (Meet 17, Teams 20-27). From 20 calls on the
  10/h target is stable (Meet 15.0% / 6.9, Teams 10.3% / 6.4; 40 calls: 12.4% / 5.1 and 10.2% / 5.3), as in R3.

## S4. Paper support package: done

- Methods appendix: `docs/METHODS_APPENDIX.md` (data, label, onset rule, scoring, features with formulas, models,
  folds and thresholds, bootstrap).
- Main results table in LaTeX: `v2/63_paper_table.py` -> `results/final/paper/table_main.tex`, written from the result
  CSVs and run by `reproduce_final.sh` (booktabs).
- Release checklist: `docs/RELEASE_CHECKLIST.md`. Done:
  - data-download script with a SHA-256 check (`v2/download_data.py`), tested to reproduce the 893-call manifest;
  - local paths and usernames removed from all tracked files (398 files). `qoe_common.provenance` now writes home
    directories as `~`, guarded by a unit test and `scrub_paths.py --check`;
  - README section for running everything;
  - torch added to the pinned requirements.

  Open for the team: the code licence, and whether to rewrite the git history (earlier commits still contain local
  paths).
- Unit tests: 95 pass.

# Round 4

Plans: `FINAL_EXPERIMENTS_PROTOCOL.md`, section "Round 4" (commit 58b07cc, before any Round 4 analysis was run).

## Flags (Round 4)

1. **Per-second flow counters keep all the warning; packet sampling does not (U1).** With packets and bytes per second
   only (14 inputs, no per-packet sizes or timing) the model warns 16.4% of Meet and 11.1% of Teams onsets >= 3 s
   ahead (full visibility 16.4% / 12.4%; differences +0.0 [-4.7, 4.8] and -1.4 [-4.9, 2.0]). Random 1-in-10 sampling
   costs 11.6 (Meet) and 5.2 (Teams) points; 1-in-100 sampling leaves almost nothing.
2. **RTP features are equivalent to IP/UDP within 5 points for Teams, not shown for Meet (U2).** The Meet sample
   could detect only a gain of about 10 points.
3. **Long Teams episodes are rarely warned (U3).** The longest third of Teams onsets: 4.1% warned >= 3 s ahead, against
   16.6% of the other onsets. The warned episodes hold 20% (Meet) and 7% (Teams) of all degraded seconds.
4. **Teams does not generalise to unseen throughput levels (U4).** Holding out the low-throughput tertile, which holds
   89 of 132 Teams onsets, lowers the warned share from 15.5% to 2.2% on the same calls. Meet shows no clear loss.

## U1. Operator-realistic visibility: done

The full view rebuilt from the raw packets equals the cached features for every call (asserted). Random forest, same
folds, h = 1, fa10 (`u1_visibility.csv`):

| View | Inputs | Meet share >= 3 s | FA/h | − full | Teams share >= 3 s | FA/h | − full |
|---|---|---|---|---|---|---|---|
| full capture | 32 | 16.4 [8.8, 24.9] | 9.9 | | 12.4 [8.0, 17.4] | 8.2 | |
| sampling 1 in 10 | 32 | 4.9 [1.1, 10.0] | 6.4 | **-11.6 [-20.4, -3.6]** | 7.3 [4.4, 10.8] | 9.0 | **-5.2 [-9.7, -0.9]** |
| sampling 1 in 100 | 32 | 0.0 [0.0, 0.0] | 4.0 | **-16.4 [-24.9, -8.8]** | 2.3 [1.2, 3.5] | 7.2 | **-10.2 [-15.1, -5.5]** |
| flow counters (pkts, bytes per s) | 14 | 16.4 [9.1, 24.6] | 8.2 | +0.0 [-4.7, 4.8] | 11.1 [7.5, 14.9] | 10.2 | -1.4 [-4.9, 2.0] |
| timestamps to 1 ms | 32 | 16.4 [8.0, 25.7] | 9.5 | +0.0 [-2.3, 2.2] | 12.1 [7.8, 16.9] | 9.5 | -0.3 [-2.1, 1.4] |
| timestamps to 10 ms | 32 | 19.6 [10.7, 29.1] | 9.6 | +3.1 [0.5, 5.6] | 10.9 [7.0, 15.3] | 9.7 | -1.5 [-3.4, 0.1] |

- **How much warning remains.** With per-second packet and byte counters the warning is unchanged: the signal is the
  per-second volume, not per-packet sizes or timing. Timestamp resolution down to 10 ms does not matter.
  Packet sampling destroys it, because a few sampled packets per second make the per-second counts too noisy. At 1 in
  100, Meet calls keep about one packet per second.
- **Deployment condition.** The counters must be exported every second. Typical NetFlow/IPFIX active timeouts (tens of
  seconds to minutes) are far too coarse. Per-second counters are available from switch or host telemetry or from
  IPFIX with 1 s intervals.

## U2. Equivalence test for RTP: done

H3 = share >= 3 s with RTP features - with IP/UDP features (random forest, fa10, h = 1), paired profile-level bootstrap
of the five-draw mean; margin 5 points (`u2_rtp_equivalence.csv`):

| App | H3 estimate | 90% CI | Equivalent within ±5 points (TOST) | Detectable gain (80% power) |
|---|---|---|---|---|
| Meet | +3.1 | [-2.6, 8.8] | no (p = 0.33) | 9.7 points |
| Teams | -1.4 | [-4.5, 1.9] | **yes (p = 0.030)** | 5.4 points |

- For Teams, the RTP features add less than 5 points: the gain is at most +1.9, and a loss of more than 4.5 points is
  excluded. For Meet the data cannot rule out a gain of up to 8.8 points; with 45 onsets only a gain of about 10
  points could be detected. The 95% intervals equal T1's profile-level ones.

## U3. What an operator would see: done

Primary operating point and random alarms at the same rule (`u3_operator_view.csv`, `u3_lead_cdf.csv`, fig8):

| Quantity | Meet model | Meet random | Teams model | Teams random |
|---|---|---|---|---|
| (a) degraded seconds in episodes warned >= 3 s | 20.0% [11.0, 29.4] | 2.0% | 7.4% [4.3, 11.2] | 2.1% |
| (b) share >= 3 s, all onsets | 16.4% [8.8, 24.9] | 1.3% | 12.4% [8.0, 17.4] | 1.2% |
| (b) longest third (Meet L >= 15.3 s, 15 onsets; Teams L >= 6.3 s, 44) | 21.3% [8.3, 35.0] | 1.3% | **4.1% [0.0, 9.8]** | 1.8% |
| (b) other two thirds by length | 14.0% [4.5, 24.9] | 1.3% | 16.6% [10.6, 23.2] | 0.9% |
| (b) deepest third (Meet depth >= 0.86, 15; Teams depth = 1, 83) | 24.0% [8.0, 41.3] | 2.7% | 12.8% [7.5, 18.9] | 1.7% |
| (d) precision | 38.4% [24.5, 51.6] | 5.3% | 46.2% [35.9, 56.8] | 9.0% |

- **(c) Lead time** (fig8): the share warned with a delivered warning of at least x s falls steadily with x. For x =
  0 / 3 / 5 / 7 s it is Meet 27.6 / 16.4 / 10.7 / 5.3% and Teams 16.7 / 12.4 / 8.0 / 3.8%; random alarms stay at or
  below 1.8% for every x.
- **Episodes.** Median length is 9 s (Meet) and 5 s (Teams). 63% of Teams onsets fall to 0 fps (depth 1), so Teams'
  "deepest third" is in effect every full freeze (83 onsets). 31% (Meet) and 36% (Teams) of episodes end at a missing
  label or the call end rather than at recovery, so their lengths are lower bounds.
- **Reading.** In Meet the model does somewhat better on long and deep episodes, the ones that matter most, and covers
  a fifth of degraded time. In Teams the long episodes are the abrupt freezes the model rarely anticipates (U3, S2),
  so warned episodes cover only 7% of degraded time. Two in five Meet alarms and almost half of Teams alarms precede
  an onset within the window.

## U4. Shift within an application: done

Held-out throughput tertile (profile mean throughput f1), trained and validated on the other two; the standard
in-application result on the same test calls as reference (`u4_shift.csv`):

| App | Held-out tertile (f1, kbit/s) | Calls (onsets) | Share >= 3 s | FA/h | Standard in-app, same calls | Difference |
|---|---|---|---|---|---|---|
| Meet | low (<= 539) | 100 (7) | 2.9 [0.0, 13.3] | 6.5 | 8.6 | -5.7 [-20.0, 0.0] |
| Meet | mid (539-2,734) | 99 (19) | 16.8 [3.3, 31.4] | 10.7 | 17.9 | -1.1 [-10.0, 6.4] |
| Meet | high (> 2,734) | 100 (19) | 24.2 [8.4, 43.0] | 8.5 | 17.9 | +6.3 [-2.7, 15.3] |
| Teams | low (<= 575) | 97 (89) | 2.2 [0.7, 4.3] | 21.2 | 15.5 | **-13.3 [-20.5, -6.9]** |
| Teams | mid (575-2,750) | 96 (23) | 2.6 [0.0, 8.6] | 0.4 | 3.5 | -0.9 [-3.0, 0.0] |
| Teams | high (> 2,750) | 96 (20) | 1.0 [0.0, 3.8] | 0.2 | 9.0 | **-8.0 [-15.3, -1.4]** |
| Meet | pooled Meet + Teams model | 299 (45) | 12.0 [4.7, 19.5] | 5.0 | 20.4 (union folds) | **-8.4 [-16.5, -1.7]** |
| Teams | pooled Meet + Teams model | 289 (132) | 16.4 [12.1, 21.0] | 12.5 | 12.4 (union folds) | **+3.9 [1.7, 6.3]** |

- **Teams depends on the throughput range it was trained on.** Its onsets concentrate in the low-throughput tertile
  (89 of 132). A model that never saw such conditions warns 2.2% of them, against 15.5% when it did. Holding out the
  high tertile also costs 8 points.
- **Meet generalises across throughput levels within the CIs**, but the low tertile has only 7 onsets.
- **Pooling the two applications** helps Teams (+3.9 points, at 2.7 more FA/h) and hurts Meet (-8.4 points, at a lower
  FA/h of 5.0). The pooled threshold is set on both applications' validation calls, so each application gets a
  different false-alarm rate: part of the difference is a shift along the operating curve, not a better or worse
  ranking.
- The false-alarm rate on a held-out tertile differs from the 10 FA/h budget (Teams low 21 FA/h, mid and high <= 0.4
  FA/h), because the budget is met on the pooled validation tertiles; the standard model shows the same pattern on
  these calls.

## U5. Processing cost: done

One process pinned to one logical CPU, one thread for every numerical library, random forest inference with n_jobs = 1;
20 calls per application, 1,461 rows (`u5_processing_cost.csv`). Hardware: Intel Core i7-1165G7 (4 cores, 8 threads,
2.8 GHz base), 15.7 GB RAM, Windows 11, Python 3.13, scikit-learn 1.9.

| Mode | ms per call-second | Concurrent calls per core |
|---|---|---|
| Streaming (features of each second, one prediction per second per call), median | 30.0 | 33 |
| Streaming, 99th percentile | 57.7 | 17 |
| Batched (all calls' rows scored in one prediction call) | 0.45 | about 2,200 |

- Streaming cost is mostly fixed per-call overhead: pandas feature code (17 ms) and a single-row forest prediction
  (12 ms). Scoring all active calls together each second removes that overhead. One core then serves about 2,000
  concurrent calls. Packet capture and parsing are not included.
- Streaming rows equal the pipeline's features in 1,460 of 1,461 rows; 12 of these differ by at most 2.5e-9, from the
  rolling standard deviation computed over a shorter series. In the remaining row, the first
  packet after two silent seconds lacks its predecessor outside the 12 s window; a deployment keeps the last packet
  time.

## U6. Real-world captures: feasibility only (no model run)

vcaml real-world archive (648 MB, 3,661 capture pairs, downloaded and paired outside the repository;
`v2/69_realworld_feasibility.py`, `u6_realworld_summary.csv`):

| | Meet | Teams | Webex | All |
|---|---|---|---|---|
| Captures | 550 | 604 | 2,507 | 3,661 |
| With a video frame-rate label | 540 | 399 | 1,987 | 2,926 |
| Label length, median (10th-90th percentile), s | 18 (16-18) | 23 (22-24) | 18 (16-21) | 18 (16-23) |
| Longest capture, s | 22 | 26 | 29 | 29 |
| Captures >= 20 s | 0.7% | 96.5% | 15.0% | 23.5% |
| Monitored hours after the 10 s startup | 1.1 | 1.4 | 4.2 | 6.8 |
| Baseline >= 10 fps reached | 71% | 89% | 74% | 76% |
| Onsets (primary rule) | 0 | 7 | 9 | 16 |

- 735 captures have no inbound video frame-rate statistic (most have an empty stats dump; one file is malformed).
- For every usable capture the packet and label clocks are both epoch times and the client address is identified.
  Downlink packets cover every label second (median), so the 1 s scoring rows and all features are computable.
- **The onset-based endpoints are not feasible.** A baseline needs the 10 s startup plus 5 labelled seconds, and a
  warning >= 3 s ahead needs an alarm at row >= 10. The earliest warnable onset is therefore at second 15, while the
  median capture ends at 18 s. 16 onsets in 2,926 captures (none in Meet) cannot support a warned share.
- **What is feasible:** the alarm and false-alarm rate of the in-lab models on real networks. The labels allow the
  same scoring mask, giving false alarms per monitored hour on about 8 scored seconds per capture: 1.1 h (Meet),
  1.4 h (Teams) and 4.2 h (Webex). With a 5 s cooldown a capture can hold at most two alarms. Not run, pending the
  team's decision.

## U6b. Alarm rate on real-world captures: done (descriptive)

Plan registered after the feasibility report (commit db38e80). The 25 fold models per application (stored scores
reproduced, asserted) with their fa10 thresholds score every real-world Meet and Teams capture. Alarms are counted,
not classified: the captures are too short for the onset rule (`u6b_realworld_alarms.csv`).

| | Meet | Teams |
|---|---|---|
| Real-world captures (folders) | 540 (12) | 399 (12) |
| Monitored hours | 1.10 | 1.44 |
| **Real-world alarms per monitored hour** | **0.0 [0.0, 0.0]** | **0.1 [0.0, 0.4]** |
| Captures with >= 1 alarm (mean of 25 models) | 0.0% | < 0.1% |
| In-lab test calls, alarms per hour, full calls | 16.5 [12.4, 20.9] | 14.9 [11.2, 18.8] |
| In-lab test calls, first 18 s (Meet) / 23 s (Teams) | 34.3 [23.8, 45.5] | 8.1 [4.6, 12.3] |

- **The model does not fire constantly on real traffic.** Over 25 models it raised no alarm on 540 real Meet captures,
  and a handful on 399 Teams captures. In-lab calls of the same length at the same thresholds draw 8-34 alarms per
  hour.
- **Why (post hoc diagnostic, one fold model per application):** the real-world calls ran on unconstrained networks.
  - Median downlink rates are 189 kB/s (Meet) and 312 kB/s (Teams), against 19 and 81 kB/s in the throttled lab.
  - 70% of real Meet seconds lie above the in-lab 90th percentile; the other 30% are very low-rate seconds, as with
    video off.
  - The highest real-world score was 0.40 against a threshold of 0.61 (Meet) and 0.67 against 0.77 (Teams).
- **Limit.** Most real traffic lies outside the conditions the model was trained on, and the in-lab alarms concentrate
  in low-throughput calls (U4). This check therefore shows that the model stays quiet on healthy real traffic; it says
  nothing about whether it would warn on real degradations.

# Round 6

Plans: `FINAL_EXPERIMENTS_PROTOCOL.md`, section "Round 6". Of Round 5, only V1 was run (alone, after W1-W6); V2-V4 were not run. X1 (real-network Teams calls) follows V1.

## Flags (Round 6): results that contradict or qualify earlier claims

1. **"At 10 FA/h" is a pooled rate, not a per-fold guarantee (W1).** At the validated 10 FA/h threshold, the test-fold
   rate exceeded 10 FA/h in 28% of fold-draw combinations in Meet and 36% in Teams (maximum 41 and 27 FA/h). Every
   claim stated "at 10 FA/h" holds on average over folds, not in each deployment. A guaranteed (conformal)
   threshold does not fix this. It bounds the per-call rate, which allows about twice the budget pooled.
2. **The one-second lead is not explained by queue build-up (W3; qualifies R2 flag 4).** A bottleneck queue reaches
   100-400 ms of slack 16-109 ms after the drop. The measured lead is 1.08 s and does not depend on the size of the
   drop (Spearman −0.09 [−0.32, 0.19]). What is supported is the order: the receiver's jitter-buffer delay rises
   before the frame rate falls, in both Meet and Teams. Text that attributes the lead to the queue filling up should
   be changed.
3. **A public real-network dataset with packet traces and frame-rate statistics does exist (W6).** Domino-IMC-Data
   (IMC 2025, CC BY 4.0) has commercial 5G calls with pcaps at both ends and WebRTC receiver statistics every
   ~100 ms. It is not Meet or Teams, and it is small (21 five-minute sessions). Any statement that no such dataset
   exists should be narrowed to "none for Meet or Teams".
4. **Unlabelled adaptation does not repair the shifts (W2).** Neither importance weighting nor per-domain
   standardisation narrows the transfer gap; both lower the warned share between applications. Standardising real
   traffic to its own level does not make the models fire on it, so the U6b quiet on real traffic is not only a
   level shift.
5. **Alarm reasons explain but do not triage (W5).** Correct and false alarms carry the same reasons in similar
   proportions. In Teams the reason for the same alarm agrees across fold draws only 49% of the time.
6. **A guarantee needs a minimum number of unlabelled calls (W1; qualifies R3).** Conformal risk control cannot
   certify any threshold with fewer than 5, 11 or 29 calibration calls at 10, 5 or 2 FA/h. R3's small subsets
   (5-10 calls) reached their rates by matching, with no guarantee.
7. **Environment rebuilt (no result changed).** The analysis environment was reinstalled from `requirements.txt`
   after its files were lost to a temporary-folder cleanup. Checks after the rebuild: every earlier figure
   regenerates byte for byte; R3, U4 and the score-store refits reproduce on 100% of calls; the benchmark
   reproduces R1 and T7 exactly.
8. **Relative features fix the overlap, not the transfer (V1).** Domain AUC between applications falls from 0.98 to 0.75, yet transfer
   warns fewer onsets (Teams target −2.4 [−4.7, −0.3] points). The transfer failure is a difference in how each
   application degrades, not only a difference in traffic level. In Teams, removing the absolute level costs 5.6 points
   in-application.
9. **Real-network Teams calls with enough quality drops are available (X1 step 1; qualifies W6 and flag 3).** The
   MMSys 2024 testbed set (real ISPs) has 981 onsets in 585 of 1,500 sampled calls under a registered rule on its
   video-quality score. W6 rated this set "no" because it lacks packet data. That is still true, and its label is a
   predicted quality score, not a frame rate. It can test real-network warning on the same features, but not the
   paper's frame-rate endpoint or its 32 IP/UDP features.
10. **Warning holds on real networks (X1 step 2; qualifies the in-lab-only scope).** On 1,500 real-ISP Teams calls, an
   IP/UDP-analogue model warns 15.8% [11.8, 19.8] of quality-drop onsets >= 3 s ahead at 9.6 FA/h, against 1.7% for
   random alarms. This is in line with vcaml Teams (12.4%). As in vcaml:
   - the model beats the byte-rate rule (+10.2 [6.0, 14.4]);
   - RTP-equivalent features add nothing.
   The label lag is 0 s, the result moves by at most 1.2 points under ±1 s shifts, and it survives measuring from the
   decline start (15.3%). Wording for the paper: these data hold 60 ms interval summaries, not raw packets. W6 ruled the
   set out for that reason; it was reconsidered because U1 showed that per-second counters carry nearly all the warning.
   The label is a predicted quality score, the network paths are unknown, and the data carry no stated licence.

## W6. Search for an existing public dataset

**Verdict: partly.** No public dataset gives Meet or Teams calls on real networks with packet traces and per-second
video labels. One dataset meets all five criteria with a different application (Domino-IMC-Data: a WebRTC client on
commercial 5G), but it is small and the session checked has no onset. One dataset matches our label and packet format
for four applications, including Meet and Teams, but uses an emulated bottleneck (Purdue VCA dataset).

Criteria: (a) per-packet data; (b) per-second or finer video labels; (c) real networks; (d) calls >= 2 min;
(e) licence allows research use and publication. "Verified" = fields read from a sample of the released archive
(`v2/71_dataset_samples.py`, output `results/final/w6_dataset_samples.json`); otherwise from the paper or release page.
Searched 2026-11-20, within the 4 h time box.

| Dataset | Applications | Network | Packet data | Labels | Calls | Licence | a b c d e | Meets | Note |
|---|---|---|---|---|---|---|---|---|---|
| vcaml real-world part ([Sharma et al., IMC 2023](https://github.com/noise-lab/vcaml)) | Meet, Teams, Webex | 15 home networks | per-packet CSV | webrtc-internals, 1 s | 3,661 captures, median 18 s | none found in the repository | ✓ ✓ ✓ ✗ ? | partly | Our in-lab source; too short for the onset rule (U6). |
| [Domino-IMC-Data](https://doi.org/10.34770/wrnz-fz39) (Yi et al., IMC 2025) | custom libwebrtc client (AV1), looped recording of a Zoom meeting | commercial 5G (T-Mobile 15 and 100 MHz), two private 5G cells, wired | pcap at both ends; per-packet join with one-way delay | WebRTC receiver statistics every ~100 ms: frames received, frame rate, freezes, jitter-buffer delay | 21 sessions (~5 min; 307 s checked), 2 receivers each; 72 GB | CC BY 4.0 | ✓ ✓ ✓ ✓ ✓ (verified) | yes, not our applications | Session 0416 (T-Mobile 15 MHz): median 22 received fps, 0 freezes, **0 onsets**. |
| [Purdue VCA dataset](https://www.cs.purdue.edu/homes/fahmy/datasets/VCAPurdue/) (Cherian, Prasad, Fahmy, PAM 2026) | Meet 659, Teams 617, Webex 635, Zoom 608 | lab testbed, bottleneck set by a software switch (bandwidth, queue size); background TCP/UDP | per-packet CSV with RTP header; queue logs | QR code per displayed frame (gives per-second frame rate); SSIM, PSNR, VIF | 2,519 calls, ~4 min (242 s checked); 380 bandwidth steps | none stated | ✓ ✓ ✗ ✓ ? (verified) | partly | Meet 2.5 -> 0.5 Mbit/s call: median 29 fps, frame rate collapses after the step, **1 onset** (s 83). |
| [MMSys 2024 challenge, testbed set](https://github.com/microsoft/RL4BandwidthEstimationChallenge) | Teams (P2P) | real ISPs, wired and wireless | no: 150 aggregated features per 60 ms step | predicted video MOS per step | 18,859 calls | "as is"; no named dataset licence | ✗ ✓ ✓ ? ? | no | The emulated sibling was used in R2. |
| [WebRTC-QoE](https://zenodo.org/records/15836614) (Zenodo 2025) | two-party WebRTC | emulated delay, jitter, loss | no | webrtc-internals dumps; per-call ACR | 300 calls | CC BY 4.0 | ✗ ✓ ✗ ? ✓ | no | |
| [Sidorov et al., Sensors 2025](https://github.com/mchlsdrv/qoe) | Zoom | lab, bandwidth limiter | per-second features | FPS, resolution, NIQE per s | 716 sessions | none stated | ? ✓ ✗ ? ? | no | |
| [WhatsApp / Zoom sets](https://arxiv.org/abs/2601.06862) (arXiv 2504.14720, 2601.06862) | WhatsApp, Zoom | Internet path, impairments imposed in the lab | packet sizes and headers | FPS per 1 s; BRISQUE, MOS | 107 x 4 min (WhatsApp) | release stated, no link found | ✓ ✓ ✗ ✓ ? | no | |
| [Uplink 4G/5G streaming](https://doaj.org/article/55c8d206524548c594e3712997aa2fcd) (IEEE Access 2025) | WebRTC and RTMP uplink streaming, not calls | commercial 4G/5G, driving | IP packet data | per-frame VMAF, PSNR, SSIM | 30 s videos | no link found | ✓ ✓ ✓ ✗ ? | no | |
| [VU Amsterdam VCS benchmark](https://zenodo.org/record/4449679) (2021) | Zoom, Teams, Discord | Ethernet, WiFi, 4G | not described | utilisation; no per-second video labels | not stated | open | ? ✗ ✓ ? ✓ | no | |
| Michel et al., IMC 2022; MacMillan et al., IMC 2021 | Zoom; Meet, Teams, Zoom | campus; lab | — | — | — | not released | — | no | No data release found. |

**Recommendation.** None replaces collecting real-network Meet and Teams calls. Two datasets are useful for narrower
questions:
- **Purdue VCA**: the best second dataset for the primary endpoint. It has our packet format and our label (frame rate,
  from QR codes), 380 bandwidth-step calls and four applications. It is emulated, so it tests replication, not real
  networks. No licence is stated, so the authors' permission is needed before publishing results on it.
- **Domino-IMC-Data**: real commercial 5G with per-packet one-way delay, jitter-buffer delay and frame rate at about
  10 Hz, CC BY 4.0. It suits the mechanism of W3 (does delay rise before the frame rate falls?) rather than the warned
  share: 21 five-minute sessions of a non-commercial client, and the session checked has no onset.

## W1. Thresholds with a guaranteed false-alarm rate

**Verdict: partly.** The guaranteed quantity, the expected per-call false-alarm rate capped at 60 FA/h, stayed within
budget in every cell. The current threshold also stayed within it in every cell, so the guarantee adds little: calls
are short, and one false alarm already reaches the cap. Fold-wise budget keeping improved at 2 and 5 FA/h, by alarming
less, and became worse at 10 FA/h (4 of 6 cells). The label-free version is the useful part. In transfer it raised
the warned share from 3.1% to 19.1% (Meet), close to in-application training (20.4%), with no target label. The cost
is a pooled false-alarm rate about twice the budget.

Script `v2/72_guaranteed_threshold.py`; outputs `results/final/w1_*.csv`, `fig9_guaranteed_threshold`. Random forest,
IP/UDP, h = 1. Five-draw means with profile-level 95% CIs. Cap B = 60 FA/h, α = b / 60, δ = 0.1 for LTT.

**Method chosen by the monotonicity check** (`w1_monotonicity.csv`):

| Version | Calibration calls checked | Neighbouring threshold pairs | Count increases | Method |
|---|---|---|---|---|
| labelled (false alarms) | 2,940 (in-app) | 91,569 | 907 (in 424 calls) | Learn-then-Test |
| label-free (all alarms) | 14,700 (in-app and transfer) | 497,881 | 0 | conformal risk control |

False alarms can rise with the threshold because removing an alarm that credited an onset lets a later, unmatched alarm
fire after the cooldown. The alarm count itself never rises. With a 5 s cooldown the greedy alarm sequence is the
largest spaced subset of the seconds above the threshold, and raising the threshold only removes seconds.

**In-application** (validation calls as calibration; 25 fold-draw combinations; diff = paired difference against
the current threshold):

| App | Budget | Version | Warned >= 3 s, % | FA/h pooled | FA/h per-call mean (capped) | Folds within budget (pooled) | Diff warned, pp | Diff FA/h |
|---|---|---|---|---|---|---|---|---|
| Meet | 2 | current (R1 rule) | 4.4 [1.1, 8.4] | 1.5 | 0.6 | 68% | | |
| Meet | 2 | guaranteed, labelled | 0.0 (no threshold certifiable) | 0.0 | 0.0 | 100% | −4.4 [−8.4, −1.1] | −1.5 |
| Meet | 2 | guaranteed, label-free | 2.2 [0.5, 4.1] | 0.5 | 0.2 | 80% | −2.2 [−5.1, 0.0] | −1.0 |
| Meet | 5 | current | 12.4 [5.8, 19.6] | 6.2 | 2.6 | 40% | | |
| Meet | 5 | guaranteed, labelled | 8.9 [3.5, 14.9] | 3.9 | 1.6 | 68% | −3.6 [−7.5, −0.4] | −2.3 |
| Meet | 5 | guaranteed, label-free | 12.0 [5.3, 19.2] | 4.9 | 2.0 | 64% | −0.4 [−2.6, 1.5] | −1.4 |
| Meet | 10 | current | 16.4 [8.8, 24.9] | 9.9 | 3.9 | 72% | | |
| Meet | 10 | guaranteed, labelled | 21.3 [11.5, 32.3] | 12.0 | 4.8 | 56% | +4.9 [1.0, 8.9] | +2.1 [1.1, 3.2] |
| Meet | 10 | guaranteed, label-free | 22.7 [12.9, 32.8] | 13.3 | 5.3 | 44% | +6.2 [2.8, 9.6] | +3.4 [2.0, 4.9] |
| Teams | 2 | current | 6.4 [3.8, 9.4] | 2.4 | 1.5 | 64% | | |
| Teams | 2 | both guaranteed versions | 0.0 (no threshold certifiable) | 0.0 | 0.0 | 100% | −6.4 [−9.4, −3.8] | −2.4 |
| Teams | 5 | current | 9.4 [5.8, 13.4] | 5.0 | 2.8 | 72% | | |
| Teams | 5 | guaranteed, labelled | 6.8 [4.0, 9.9] | 2.9 | 1.7 | 84% | −2.6 [−4.0, −1.3] | −2.1 |
| Teams | 5 | guaranteed, label-free | 6.5 [3.8, 9.7] | 1.7 | 1.2 | 100% | −2.9 [−4.5, −1.5] | −3.2 |
| Teams | 10 | current | 12.4 [8.0, 17.4] | 8.2 | 4.5 | 64% | | |
| Teams | 10 | guaranteed, labelled | 12.7 [8.4, 17.7] | 9.5 | 5.1 | 60% | +0.3 [−1.1, 1.8] | +1.3 [0.5, 2.2] |
| Teams | 10 | guaranteed, label-free | 12.4 [8.1, 17.4] | 8.8 | 4.8 | 72% | 0.0 [−1.9, 1.7] | +0.6 [−0.3, 1.6] |

**Transfer** (label-free; unlabelled target calls outside the test fold; diff against the source threshold):

| Target | Budget | Version | Warned >= 3 s, % | FA/h pooled | Per-call mean | Folds within budget | Diff warned, pp |
|---|---|---|---|---|---|---|---|
| Meet | 10 | source threshold (R1 rule) | 3.1 [0.9, 6.0] | 2.9 | 1.1 | 96% | |
| Meet | 10 | guaranteed, label-free | 19.1 [10.9, 27.9] | 19.8 [15.7, 24.2] | 7.2 | 4% | +16.0 [9.7, 22.5] |
| Meet | 10 | R3 rate-matched (reference) | 11.6 [5.5, 18.3] | 11.6 | 4.4 | 36% | +8.4 [4.2, 13.2] |
| Meet | 10 | in-application training (reference) | 20.4 [11.2, 31.1] | 9.3 | 3.8 | 72% | |
| Meet | 5 | guaranteed, label-free | 8.9 [3.6, 15.1] | 8.5 | 3.2 | 28% | +6.7 [2.6, 11.4] |
| Meet | 2 | guaranteed, label-free | 3.6 [0.5, 7.6] | 3.4 | 1.3 | 36% | +3.1 [0.0, 7.0] |
| Teams | 10 | source threshold (R1 rule) | 3.8 [1.8, 6.2] | 2.5 | 1.5 | 92% | |
| Teams | 10 | guaranteed, label-free | 9.7 [6.3, 13.5] | 9.6 [6.9, 12.5] | 5.6 | 64% | +5.9 [3.6, 8.4] |
| Teams | 10 | R3 rate-matched (reference) | 8.0 [5.0, 11.6] | 8.2 | 4.7 | 68% | +4.2 [2.5, 6.3] |
| Teams | 10 | in-application training (reference) | 12.4 [8.5, 16.8] | 9.8 | 5.3 | 60% | |
| Teams | 5 | guaranteed, label-free | 4.7 [2.1, 7.8] | 4.3 | 2.7 | 68% | +1.5 [−0.2, 3.4] |
| Teams | 2 | guaranteed, label-free | 2.3 [0.6, 4.3] | 1.4 | 0.9 | 76% | +2.0 [0.5, 3.8] |

**Number of unlabelled calibration calls** (transfer, label-free, 20 subsets x 5 folds per cell; `w1_sample_size.csv`).
Even with zero loss, conformal risk control needs 1 / (n + 1) <= α, so n >= 5, 11 and 29 calls for 10, 5 and 2 FA/h.
With fewer calls no finite threshold is certified and the method does not alarm:

| Target | Budget | n = 5 | n = 10 | n = 20 | n = 40 |
|---|---|---|---|---|---|
| Meet | 10 | no alarm | no alarm | 12.9% warned; budget kept in 50% of folds | 15.8%; 25% |
| Meet | 5 | no alarm | no alarm | no alarm | 6.3%; 61% |
| Teams | 10 | no alarm | no alarm | 6.9%; 76% | 8.3%; 77% |
| Teams | 5 | no alarm | no alarm | no alarm | 3.4%; 85% |
| both | 2 | no alarm | no alarm | no alarm | no alarm |

**What the guarantee means here.** Calls are short (monitored 28 s in Meet, 46 s in Teams), so a single false alarm
already gives a per-call rate of 78-128 FA/h, above the 60 FA/h cap. The capped loss is then close to "the call had a
false alarm". Its mean on test calls was 35-60% of the pooled rate. A guarantee on it still allows a pooled rate of
about twice the budget (transfer, Meet: 19.8 FA/h at a 10 FA/h budget). At 2 FA/h, Learn-then-Test cannot certify any
finite threshold from about 60 calibration calls: (1 − 1/30)^60 = 0.13 > δ even with zero observed loss. These
properties follow from the registered cap and call lengths; B and α were not changed.

## W3. A queue model of the one-second lead

**Verdict: partly.** The model explains the order of events but not the timing. The receiver's jitter-buffer delay
leaves its normal range before the frame rate falls in both applications (prediction 2). In Teams, onsets with more
jitter-buffer delay are more often warned (prediction 3). The queue-filling time the model predicts is 10-70 times
shorter than the measured lead, and the lead does not depend on the size of the drop (predictions 1 and 4). Most of
the one-second lead is therefore not queue build-up. It is a reaction time the model does not specify: the
application's adaptation, or the quality score's own response.

Model and predictions: `docs/W3_LEAD_MODEL.md`, committed before the data were opened (1820fb1). Script
`v2/73_lead_model.py`; outputs `results/final/w3_*.csv`, figure `fig10_lead_model`. The MMSys quality score is a
predicted video quality, not frame rate. The two datasets are reported separately.

| Prediction | Data | Result | Verdict |
|---|---|---|---|
| 1. Larger drops give shorter leads | MMSys, 108 drops in 25 calls with both times observed (of 128; quality drop censored in 17, not measurable in 3, delay rise censored in 3) | Spearman(ρ, lead) = −0.09 [−0.32, 0.19]; ρ from 0.10 to 0.50 (median 0.24) | not supported |
| 2. Jitter-buffer delay departs before the frame rate | vcaml Meet, 27 onsets with both series | jitter buffer first 44%, frame rate first 15%, same second 41%; difference +0.30 [0.03, 0.60] | supported |
| | vcaml Teams, 121 onsets | 36% vs 16%, same second 49%; +0.20 [0.05, 0.34] | supported |
| 3. More jitter-buffer delay, more often warned (mean over −5..−1 s, warned minus missed) | vcaml Meet, 44 onsets (7 warned per draw) | −2.4 ms [−15.5, 10.8] | not supported |
| | vcaml Teams, 130 onsets (16 warned per draw) | +28.7 ms [7.4, 48.8] | supported |
| 4. Queue term of the right order of magnitude | MMSys | measured median lead 1.08 s [0.90, 1.38]; predicted median queue term 16, 47 and 109 ms for S = 100, 200 and 400 ms (measured / predicted 10-68) | not supported |

**Secondary and model checks (MMSys, descriptive).**
- With the pre-drop receive rate as the sender rate, the queue term is 35, 105 and 245 ms (measured / predicted
  4.4-31). Before the drop the sender used a median 72% of the capacity, above it in only 4% of drops.
- The delay rise itself comes later than the model predicts: measured median 0.18 s after the drop, predicted
  13 ms. The queue builds more slowly than "sender at full capacity" assumes.
- Prediction 3, reference level (median over −15..−6 s, before the rise): Meet −1.4 ms [−13.9, 11.3], Teams
  +51.7 ms [26.2, 78.2]. In Teams the difference is present before the rise begins, so it reflects slack rather than
  the rise.

**Event study (fig10, vcaml).** In Meet the median jitter-buffer delay rises from about 8 s before the onset (+20% by
−3 s, +35% at −1 s) while the frame rate declines from −4 s, consistent with S2 (Meet lowers frame rate and bit rate
together). In Teams the jitter-buffer delay rises slowly (+8% by −3 s, +11% at −1 s) while the frame rate holds at its
reference until the onset second and then collapses to 39%. This fits Teams protecting its frame rate until the buffer
runs out.

**What the model does and does not explain.** It gives the right order (network delay, then jitter buffer, then frame
rate) and a reason why Teams onsets with more buffered delay are more warnable. It does not give the size of the lead:
filling a queue to a few hundred milliseconds of slack takes tens of milliseconds after a 50-90% capacity drop. The
remaining second is the "a" term of the model, which was left unspecified.

## W5. An operator's view: cost-benefit and a reason for each alarm

**Verdict: partly.** Under the assumed values, a correct warning saves at most a few degraded seconds per false alarm
(0.1-7.5 s across the grid). The benefit exceeds the cost only if acting on an alarm costs about one degraded
second or less and the action usually works. At an assumed cost of 5 s per alarm, no combination pays off. The
per-alarm reasons are plausible and differ by application in the way S2 predicts: Meet alarms are byte-rate drops,
Teams alarms are changes in packet sizes and timing. They do not separate correct from false alarms, and in Teams
they agree across fold draws only half the time.

Script `v2/75_operator_value.py`; outputs `results/final/w5_*.csv`; figures `fig11_costbenefit` and an updated
`fig4_timelines`. Random forest, IP/UDP, h = 1, R1 rule. All rates here are per monitored hour (every second after
the startup), so false alarms are slightly lower than the standard FA/h, which counts only unmasked hours.

### Part A. Measured inputs (five-draw means, profile-level CIs)

| App | Budget | Alarms / h | False alarms / h | Correct alarms (>= 3 s) / h | Precision | Mean warned episode (s) | Warned episodes truncated |
|---|---|---|---|---|---|---|---|
| Meet | 2 | 2.9 [1.6, 4.3] | 1.3 | 0.9 [0.2, 1.8] | 55% | 11.6 | 50% |
| Meet | 5 | 11.2 [8.0, 14.5] | 5.5 | 2.4 [1.0, 4.0] | 42% | 14.0 | 46% |
| Meet | 10 | 16.5 [12.4, 20.9] | 8.8 | 3.2 [1.6, 5.0] | 38% | 13.4 | 43% |
| Meet | 20 | 24.4 [19.1, 29.9] | 13.8 | 4.7 [2.3, 7.3] | 36% | 13.1 | 43% |
| Teams | 2 | 5.6 [3.9, 7.6] | 2.1 | 2.3 [1.3, 3.5] | 59% | 5.0 | 64% |
| Teams | 5 | 9.6 [7.1, 12.7] | 4.4 | 3.4 [2.0, 5.1] | 51% | 5.1 | 63% |
| Teams | 10 | 14.9 [11.2, 18.8] | 7.2 | 4.5 [2.8, 6.5] | 46% | 4.9 | 57% |
| Teams | 20 | 25.5 [20.3, 31.3] | 14.0 | 6.3 [4.3, 8.6] | 37% | 5.7 | 50% |

Meet at 1 FA/h equals 2 FA/h (the same thresholds). Half of the warned episodes end at the call end or at a missing
label rather than at recovery, so episode lengths and savings are lower bounds (calls last 38 and 56 s).

### Part A. Cost-benefit under ASSUMED q, f, c (fig11; full grid in `w5_costbenefit_grid.csv`)

Saved degraded seconds per false alarm, over the whole assumed grid (q x f from 0.05 to 0.8): Meet 0.2-7.5 s,
Teams 0.1-4.4 s, falling as the budget rises. At the central assumption (q = f = 0.5): Meet 2.4 s at 2 FA/h and 1.2 s
at 10 FA/h; Teams 1.4 s and 0.8 s.

Net degraded seconds saved per monitored hour, ASSUMED q = f = 0.5:

| App | Budget | c = 0 | c = 1 s per alarm | c = 5 s per alarm |
|---|---|---|---|---|
| Meet | 2 | +3.1 [0.7, 5.9] | +0.2 [−1.8, 2.5] | −11.2 |
| Meet | 10 | +10.7 [5.0, 17.2] | −5.8 [−11.5, −0.1] | −71.9 |
| Teams | 2 | +2.9 [1.4, 4.6] | −2.8 [−4.3, −1.3] | −25.4 |
| Teams | 10 | +5.5 [3.2, 8.1] | −9.4 [−12.5, −6.7] | −69.0 |

At c = 1, 22 of the 90 (app, budget, q, f) cells are positive (16 in Meet). All but two have f = 1 or q = 0.8;
the exceptions are Meet at 1-2 FA/h with q = f = 0.5 (+0.2 s per hour). Only Meet with q = 0.8 and f = 1 has a CI above 0 (+6.9 to +24.3 s per hour across budgets). At c = 5
no cell is positive.

### Part B. A reason for each alarm (TreeSHAP; 191 Meet and 272 Teams alarms over 25 fold-draw combinations)

| App | Alarm kind | Alarms | byte rate fell | packet rate fell | packet timing changed | packet sizes changed | other |
|---|---|---|---|---|---|---|---|
| Meet | correct | 62 | 89% | 2% | 10% | 0% | 0% |
| Meet | false | 102 | 79% | 0% | 21% | 0% | 0% |
| Meet | during degradation | 27 | 100% | 0% | 0% | 0% | 0% |
| Teams | correct | 110 | 5% | 5% | 44% | 45% | 0% |
| Teams | false | 131 | 8% | 11% | 40% | 39% | 2% (packet rate rose) |
| Teams | during degradation | 31 | 6% | 6% | 45% | 42% | 0% |

No alarm had bursts or silence as its top family, and none had "byte rate rose". **Stability:** of the alarms
raised in two or more fold draws, the same reason was given in 74% of draw pairs in Meet (46 alarms, 147 pairs) and
49% in Teams (59 alarms, 146 pairs). The reason is determined by the top family here, so family agreement is the
same. fig4 now labels each example alarm: the warned Teams onset is "packet sizes changed", the false alarm "packet
timing changed".

**Reading.** The reasons follow the applications' adaptation (S2). Meet lowers its bit rate with the frame rate, so
its alarms are byte-rate drops. Teams first cuts bytes per frame and resolution, so its alarms are size and timing
changes. An operator would see the same reason for correct and false alarms in similar proportions, so the reason
explains an alarm but does not help to triage it.

## W2. Adapting the model with unlabelled target traffic

**Verdict: partly (registered rule), in effect did not work.** Of eight settings (two transfer directions, six
held-out throughput tertiles), one adaptation reduced the gap. Per-domain standardisation raised Teams' low-throughput
tertile from 0.2% to 2.9% warned >= 3 s (+2.7 [0.4, 5.8] points), against 15.5% with in-domain training. Everywhere
else the two methods were neutral or harmful. Between applications they lowered the warned share (Meet target:
importance weighting −6.7 points, standardisation −10.7). The diagnostics explain why. Source and target rows are
almost perfectly separable (domain AUC 0.92-0.995 for transfer, Teams and real traffic), so the weights rest on
4-16% of the training rows. Re-weighting or re-scaling cannot create training examples of conditions the source
never contains. On real-world captures, adaptation did not make the models fire.

Script `v2/74_unlabelled_adaptation.py`; outputs `results/final/w2_{cross,u4,realworld}.csv` and `_diagnostics.csv`.
Round 5 (V1-V3) was not run, so no V row appears. Reproduction checks: no adaptation with rate matching reproduces R3
on 100% of calls; U4's labelled-source condition reproduces U4 on 100% of calls.

**Diagnostics** (means over folds and draws; ESS = effective sample size of the clipped weights as a share of the
source training rows):

| Setting | Domain AUC | ESS share | Weights clipped |
|---|---|---|---|
| Teams -> Meet | 0.979 | 6.5% | 1.7% |
| Meet -> Teams | 0.976 | 9.6% | 1.0% |
| Meet hold-out low / mid / high | 0.90 / 0.68 / 0.77 | 15% / 66% / 46% | 1-2% |
| Teams hold-out low / mid / high | 0.995 / 0.92 / 0.97 | 4% / 15% / 8% | 1-2% |
| Real-world Meet / Teams | 0.995 / 0.923 | 10% / 16% | 1% / 2% |

**Cross-application** (primary threshold: rate matching on the unlabelled target calls):

| Target | Method | Warned >= 3 s, % | FA/h | Minus no adaptation, pp | Minus in-domain, pp |
|---|---|---|---|---|---|
| Meet | no adaptation | 11.6 [5.5, 18.3] | 11.6 | | −8.9 [−20.0, 1.5] |
| Meet | importance weighting | 4.9 [2.2, 7.8] | 12.6 | −6.7 [−13.0, −1.0] | −15.6 [−26.8, −5.4] |
| Meet | per-domain standardisation | 0.9 [0.0, 3.1] | 12.9 | −10.7 [−17.5, −4.3] | −19.6 [−30.7, −10.0] |
| Meet | in-domain training (labelled) | 20.4 [11.2, 31.1] | 9.3 | | |
| Teams | no adaptation | 8.0 [5.0, 11.6] | 8.2 | | −4.4 [−9.1, 0.3] |
| Teams | importance weighting | 8.0 [4.9, 11.5] | 9.7 | 0.0 [−1.9, 1.8] | −4.4 [−9.2, 0.2] |
| Teams | per-domain standardisation | 0.2 [0.0, 0.5] | 15.5 | −7.9 [−11.3, −4.9] | −12.3 [−16.7, −8.3] |
| Teams | in-domain training (labelled) | 12.4 [8.5, 16.8] | 9.8 | | |

With the W1 label-free threshold the ordering is the same: importance weighting −10.2 / −0.9 and standardisation
−17.3 / −9.2 points against no adaptation (Meet / Teams target).

**Throughput hold-out** (rate matching; differences against no adaptation):

| App | Held-out tertile | No adaptation | Importance weighting | Per-domain standardisation | In-domain (labelled) |
|---|---|---|---|---|---|
| Meet | low | 5.7 | −2.9 [−26.7, 5.7] | −2.9 [−26.7, 5.7] | 8.6 |
| Meet | mid | 6.3 | 0.0 [−6.2, 4.5] | −3.2 [−16.7, 8.6] | 17.9 |
| Meet | high | 15.8 | −6.3 [−14.4, −1.0] | −10.5 [−26.3, 3.0] | 17.9 |
| Teams | low | 0.2 | +0.7 [0.0, 1.6] | **+2.7 [0.4, 5.8]** (FA/h +8.1 [−0.6, 19.2]) | 15.5 |
| Teams | mid | 13.9 | −1.7 [−6.7, 1.8] | −6.1 [−25.6, 10.7] | 3.5 |
| Teams | high | 25.0 | 0.0 [0.0, 0.0] | −17.0 [−37.3, 7.1] | 9.0 |

The rate-matched thresholds operate at a different point than the labelled in-domain reference. In Teams' mid and
high tertiles, rate matching on the held-out calls gives about 10 FA/h, where the labelled threshold gives 0.2-0.4
FA/h on these calls. The warned shares in those two rows are therefore not comparable across columns, only within
the adaptation columns.

**Real-world captures** (adaptation on one half of the capture folders, alarms counted on the other half; 25 models
per application, source fa10 threshold of each method):

| App | Evaluation captures (h) | No adaptation | Importance weighting | Per-domain standardisation |
|---|---|---|---|---|
| Meet | 282 (0.60 h) | 0.0 alarms/h | 0.5 [0.0, 0.9] | 0.0 |
| Teams | 191 (0.71 h) | 0.0 | 0.0 | 0.0 |

Standardising the real traffic to its own mean and spread did not bring its scores up to the in-lab thresholds. The
U6b explanation (real traffic lies outside the in-lab training range) is therefore not only a shift in level.

## W4. Benchmark package

**Verdict: worked, with two gaps.** A new user can install, download and evaluate the example model with the three
commands in `benchmark/README.md`. The scorer equals the paper's code on every call, and all 50 reference checks
reproduce the paper's numbers exactly. Gaps: the licence was undecided at the time (since chosen: MIT, 2026-11-20), and the
Round 5 final pipeline (V3) is absent because Round 5 was not run. Not published; no archive DOI.

- **Contents** (`benchmark/`): `TASK.md` (fixed task), `qoe_bench/scoring.py` (standalone scorer, numpy only),
  `qoe_bench/data.py`, `evaluate.py` (one command; validation thresholds, five-draw means, profile-level CIs),
  `prepare.py` (download with SHA-256 check, features, labels, folds), `examples/logreg.py` (complete model in 24
  lines), `make_reference.py`, version 0.1.0, `CHANGELOG.md`.
- **Tests** (16, pass): scoring rules on hand-made cases (hit, late warning, early alarm, false alarm, two alarms for one
  onset, alarm during an episode, horizon, cooldown and startup, onset rule, recovery mask, unreachable budget) and
  equality with `v2` on every in-lab Meet and Teams call (onsets, masks, alarms, per-call scoring, thresholds at all
  budgets).
- **Acceptance** (`benchmark/reference/acceptance.csv`): random forest IP/UDP (h = 1, 3, 5) and IP/UDP + RTP,
  traffic-change rule and random alarms equal `r1_operating_curve.csv` at every budget (48 of 48). The GRU equals T6 at
  10 FA/h (2 of 2). Logistic regression and gradient boosting, refitted with the T7 settings, equal T7 (13.8 / 10.8%
  and 8.9 / 7.4%). The example model, trained on the rounded feature file, gives the same 8.9% for Meet as T7's
  logistic regression.

| Model (warned >= 3 s at 10 FA/h, h = 1) | Meet | Teams |
|---|---|---|
| Random forest, IP/UDP | 16.4 [8.8, 24.9] | 12.4 [8.0, 17.4] |
| Random forest, IP/UDP + RTP | 19.6 [11.2, 29.4] | 11.1 [7.0, 15.9] |
| Gradient boosting (histogram) | 13.8 [6.5, 21.7] | 10.8 [7.2, 14.8] |
| Logistic regression | 8.9 [2.8, 16.5] | 7.4 [3.6, 11.5] |
| GRU (11 s window) | 8.0 [3.9, 12.9] | 3.6 [2.0, 5.4] |
| Traffic-change rule | 0.0 [0.0, 0.0] | 6.8 [2.9, 11.0] |
| Random alarms | 1.3 [0.0, 3.2] | 1.2 [0.5, 2.1] |

## V1. Features relative to the call's own last 10 seconds

**Verdict: did not work.** Relative features did what they were meant to do for the inputs: source and target traffic
now overlap much more (domain AUC between applications 0.98 -> 0.75). Warnings still did not transfer. Between
applications, V1 warned fewer onsets than IP/UDP in both directions (Meet target −1.8 [−4.9, 0.9], Teams target −2.4
[−4.7, −0.3] points). No held-out throughput tertile improved with a CI above 0. In-application, V1 costs Teams 5.6
points [1.5, 10.3]. So the transfer failure is not only an input-distribution problem. The link between traffic
changes and frame-rate drops differs between the applications (S2: Meet lowers bit rate together with the frame rate;
Teams cuts bytes per frame and holds the frame rate). Making the inputs overlap cannot repair a difference in that
link. Round 5's V2-V4 were not run.

Plan: `FINAL_EXPERIMENTS_PROTOCOL.md`, V1 (337cb4c). Script `v2/76_relative_features.py`; outputs
`results/final/v1_{inapp,cross,u4,realworld}.csv` and `_auc.csv`. Feature: (x − median of the previous 10 rows) /
(|x| + |median| + 1e-12) for each of the 32 IP/UDP features. Random forest, h = 1. IP/UDP reproduces the score store,
the transfer experiment and U4 exactly (asserted).

**Overlap** (domain-classifier AUC, same rows; 0.5 = indistinguishable):

| Setting | IP/UDP | V1 |
|---|---|---|
| Teams -> Meet / Meet -> Teams | 0.979 / 0.976 | 0.755 / 0.753 |
| Meet hold-out low / mid / high | 0.90 / 0.69 / 0.77 | 0.67 / 0.55 / 0.61 |
| Teams hold-out low / mid / high | 0.995 / 0.92 / 0.96 | 0.81 / 0.66 / 0.73 |
| Real-world Meet / Teams | 0.997 / 0.930 | 0.813 / 0.922 |

**Warned >= 3 s at 10 FA/h** (paired differences against IP/UDP on the same calls and folds):

| Setting | Threshold | IP/UDP, % | V1, % | V1 − IP/UDP, pp | V1 + absolute − IP/UDP, pp |
|---|---|---|---|---|---|
| In-application, Meet | validation fa10 | 16.4 | 21.8 | +5.3 [−2.3, 13.8] | +3.1 [−1.5, 7.6] |
| In-application, Teams | validation fa10 | 12.4 | 6.8 | **−5.6 [−10.3, −1.5]** | +2.4 [−1.0, 5.4] (FA/h +2.6 [1.0, 4.3]) |
| Teams -> Meet (primary) | source fa10 | 3.1 | 1.3 | −1.8 [−4.9, 0.9] | −1.8 [−4.1, 0.0] |
| Meet -> Teams (primary) | source fa10 | 3.8 | 1.4 | **−2.4 [−4.7, −0.3]** | −2.3 [−3.7, −0.8] |
| Teams -> Meet | rate-matched | 11.6 | 3.6 | −8.0 [−14.5, −2.5] | −2.7 [−8.6, 2.8] |
| Meet -> Teams | rate-matched | 8.0 | 4.5 | −3.5 [−7.2, 0.1] | −0.3 [−2.5, 2.0] |

Throughput hold-out, source fa10, V1 − IP/UDP: Meet low +8.6 [0.0, 40.0] (7 onsets), mid −4.2 [−13.8, 6.2], high −9.5
[−26.7, 5.3]; Teams low +1.8 [−1.3, 5.1], mid 0.0, high +1.0 [−3.5, 4.6]. None has a CI above 0. V1 + absolute in
Teams' low tertile warns 23.6% (+21.3 [15.3, 27.5]), but at 88.7 FA/h: its source threshold does not hold the budget
there, so this is not a gain. With rate matching, the same cell is +3.6 [1.3, 6.4] at 10.9 FA/h.

**Real-world captures** (all 939; 25 models per application, fa10 thresholds): V1 raises 0.36 alarms per hour in Meet
[0.07, 0.70] (IP/UDP 0.0) and 0.08 in Teams (IP/UDP 0.11). In-lab test calls at the same thresholds give 20.3 and
14.2 per hour. Relative features did not make the models fire on real traffic.

**Reading.** In Teams the absolute level carries information that V1 removes. Low-throughput Teams calls hold 89 of
its 132 onsets (U4), so knowing that a call is in a low-throughput state helps in-application. Between applications,
the features now overlap, but the same relative change means different things: a byte-rate drop precedes a Meet
frame-rate drop, while Teams first shrinks its frames and keeps its frame rate (S2, W3, W5). Transfer needs either
labelled target data (T10) or features of the application's adaptation, not of the traffic level.

## X1. Real-network Teams calls (MMSys 2024 testbed set): step 1, feasibility

**Verdict: worked (the step-2 bar is met).** At the registered 0.5 drop, the pooled sample of 1,500 calls has 981 onsets
in 585 calls (bar: >= 100 onsets in >= 50 calls). The bar is also met at the 1.0 drop (289 onsets in 168 calls) and in
every single policy at 0.5. No model was run. Step 2 needs its own registered plan. What step 1 does not settle:
- The label is a predicted quality score, not a measured frame rate. A typical onset falls from 4.22 to a minimum of
  3.31 (medians, 0-5 scale), and whether a viewer notices such a fall is not known.
- Most onsets are abrupt (58% at 0.5, 89% at 1.0). That leaves little ramp to warn on.

Plan: `FINAL_EXPERIMENTS_PROTOCOL.md`, X1 step 1 (27b8020). The sample list was committed before any label was read
(4608169). Script `v2/77_testbed_feasibility.py`; outputs in `results/final/x1_testbed/`: `x1_sample.csv`,
`x1_calls.csv`, `x1_onsets.csv`, `x1_summary.csv`, `x1_features.csv`, `x1_meta.json`, and `x1_diagnostics.csv` (post
hoc). The archive listing has 18,860 call files; W6 quoted 18,859 from the release documentation.

**Onsets per group** (registered rule. Abrupt = quality falls >= 0.5 between second t−1 and t. "From baseline" = median
seconds from the last second within 0.1 of the baseline to the onset.)

| Group | Calls | Onsets, 0.5 | Calls with onset, 0.5 | Onsets, 1.0 | Calls with onset, 1.0 | Abrupt, % (0.5 / 1.0) | From baseline, s (0.5 / 1.0) | Median episode, s (0.5 / 1.0) |
|---|---|---|---|---|---|---|---|---|
| **All policies (primary)** | 1,500 | **981** | **585** | 289 | 168 | 58.1 / 88.9 | 2 / 3 | 3 / 7 |
| v0 | 363 | 231 | 142 | 83 | 52 | 54.1 / 85.5 | 2 / 3 | 3 / 9 |
| v1 (secondary: most calls) | 373 | 170 | 104 | 38 | 24 | 58.8 / 89.5 | 2 / 2 | 3 / 5.5 |
| v2 | 215 | 156 | 79 | 56 | 24 | 59.6 / 87.5 | 2 / 3 | 3 / 6 |
| v3 | 190 | 200 | 107 | 78 | 46 | 65.0 / 91.0 | 2 / 3 | 3 / 7 |
| v4 | 194 | 125 | 86 | 16 | 10 | 58.4 / 100.0 | 2 / 2 | 2 / 3.5 |
| v5 | 165 | 99 | 67 | 18 | 12 | 49.5 / 88.9 | 2 / 4 | 3 / 60.5 |

The secondary policy (v1) alone meets the bar at 0.5 (170 onsets in 104 calls) but not at 1.0 (38 onsets).
At 1.0, v5's long median episode rests on only 18 onsets.

**Grouping.** The data have no node or node-pair identifier, so the number of distinct node pairs cannot be reported.
The sample spans 189 blocks of 100 consecutive call numbers (median 8 sampled calls per block). 173 of the 189 blocks
contain an onset at 0.5. Onsets are therefore not confined to a few batches, as far as this proxy shows. Calls with
onsets have a median of 1 onset (maximum 11). The top 10% of these calls hold 27% of the onsets.

**Call lengths.** Median 218 s (10th-90th percentile 215-221 s) in every policy. Onsets fall at a median of second 116.

**Missing per-second quality.** 7.9% of seconds overall (7.8-8.0% per policy), all at the ends of the call (post hoc
diagnostic). Quality is first reported at a median of second 16 (90th percentile 18, maximum 31), and 2.7% of the
last tenth of each call is missing. No second is missing between the first and last labelled second of any call. No
onset has a missing second in t−3..t+1, and 0.13% of the seconds within ±5 s of onsets are missing (at the call
ends). With the 10 s start-up and the five baseline seconds required, the first possible onset is near second 21.

**Quality scale** (post hoc). Per-second quality percentiles: 1st 1.47, 10th 3.76, 50th 4.26, 90th 4.37, 99th 4.40.
At 0.5 onsets: median baseline 4.22; minimum quality median 3.31 (10th percentile 1.22). Episodes last a median of 3 s
(90th percentile 22 s).

**Feature groups.** Each of the 15 testbed features occupies 10 observations: feature f is observations 10f..10f+9.
Slots 0-4 are 60 ms windows (slot 0 the most recent) and slots 5-9 are 600 ms windows. Five features each are
observable from IP/UDP headers, need RTP headers, or need sender timestamps (endpoint only):

| Group | Features (index) | Count |
|---|---|---|
| IP/UDP headers | receiving rate (0), received packets (1), received bytes (2), packet inter-arrival time (8), packet jitter = inter-arrival standard deviation (9) | 5 |
| RTP headers | packet loss ratio (10), average lost packets (11), video packet share (12), audio packet share (13), probing packet share (14) | 5 |
| Sender timestamps (endpoint only) | queuing delay (3), delay (4), minimum seen delay (5), delay ratio (6), delay average-minimum difference (7) | 5 |

The testbed computes these features itself. Without packet data, step 2 can use the five IP/UDP features as given, but
not the paper's 32 IP/UDP features.

**Run notes.** Reading the 1,500 calls took 6,332 s. The summary step then stopped on a column-name error, after the
per-call and per-onset files had been written. The tables were rebuilt from those files (`--summary`). No call was
re-read and no rule was changed. The diagnostics (`--diagnose`) were added after the summary was seen and are
descriptive only.

## X1 step 2. Early warning on the real-network Teams calls

**Verdict: worked.** The registered model warns 15.8% [11.8, 19.8] of the 981 onsets at least 3 s ahead, at 9.6 test false alarms/h
(fa10, h = 1 s, all policies pooled, block bootstrap). Random alarms warn 1.7%, so the difference is +14.1 points
[10.2, 18.1], which meets the registered rule (block-bootstrap CI above 0 at the primary shift). This is close to the vcaml
in-lab figures at the same operating point (Teams 12.4% [8.0, 17.4], Meet 16.4% [8.8, 24.9]). The model also beats the
byte-rate rule by +10.2 points [6.0, 14.4]. RTP-equivalent features add nothing (+0.1 [−0.7, 0.8]). Limits:
- The label is a predicted quality score (0-5), not a frame rate.
- The features are 60 ms interval summaries computed by the receiving endpoint, not packets.
- True network paths are unknown. Blocks of 100 call numbers stand in for them in the folds and the bootstrap.
- No licence is stated for these data.

Plan: `FINAL_EXPERIMENTS_PROTOCOL.md`, X1 step 2 (3fe3b42). The label lag was committed before any model was fitted
(d5889d6). Script `v2/78_testbed_warning.py`; outputs in `results/final/x1_testbed/`: `x1_step2_lag.csv`,
`x1_step2_lag_calls.csv`, `x1_step2.csv` (every condition, group, horizon and budget), `x1_step2_decline.csv`,
`x1_step2_meta.json`, `x1_step2_log.txt`. All 1,500 step 1 calls, no call re-read. Five fold draws over 189 blocks.

**Label lag (stage A).** Correlation of first differences, quality against receiving rate, pooled over calls: 0.387 at
lag 0, and between −0.115 and 0.046 at every other lag from −5 to 5 s. Of the 1,500 calls, 1,434 peak at lag 0. L* = 0, so the
primary analysis uses no shift; the sensitivities are −1 s and +1 s. A lag of 0 means the quality score falls in the
same second as the receiving rate, at this one-second resolution. It does not separate a delay of the score from a true
lead of the network, but a shift by it would have changed nothing.

**Primary results** (all policies, 981 onsets, five-draw mean, block bootstrap; call-level CIs are within 0.01 of these)

| Method | h | Warned >= 3 s | Minus random | Recall (any warning) | Test FA/h |
|---|---|---|---|---|---|
| **Random forest, IP/UDP (20 features)** | **1** | **15.8% [11.8, 19.8]** | **+14.1 [10.2, 18.1]** | 23.0% | 9.6 [7.7, 11.4] |
| Random forest, IP/UDP + RTP-equivalent (25) | 1 | 15.9% [11.9, 19.9] | +14.2 [10.3, 18.1] | 23.8% | 9.5 |
| Byte-rate rule | 1 | 5.6% [4.3, 6.9] | | 8.5% | 8.7 |
| Random alarms | 1 | 1.7% [1.3, 2.0] | | 2.3% | 7.9 |
| Random forest, IP/UDP | 3 | 15.3% [11.6, 19.1] | +13.6 [9.9, 17.3] | 17.6% | 9.6 |
| Random forest, IP/UDP | 5 | 12.6% [9.4, 15.8] | +11.1 [7.9, 14.3] | 12.6% | 9.5 |

Paired differences, h = 1:
- Random forest minus the byte-rate rule: +10.2 [6.0, 14.4].
- RTP minus IP/UDP: +0.1 [−0.7, 0.8] at h = 1 and +0.1 at h = 3. At h = 5 it is −0.7 [−1.5, 0.0], also no gain.

Other budgets at h = 1:
- fa5: 10.4% [7.5, 13.5] at 4.8 FA/h.
- fa20: 18.2% [13.9, 22.5] at 12.7 FA/h. The fa20 threshold was set on validation calls, but the test rate stayed below 20 FA/h.

The five draws give 14.7-17.0%. Random alarms fired at a lower test rate (7.9 FA/h) than the model (9.6). This does not
explain the gap: scaled to the model's rate, random alarms would warn about 2%.

**Per policy** (IP/UDP, h = 1, fa10; models trained on all policies; block bootstrap within the policy)

| Policy | Calls | Onsets | Warned >= 3 s | Minus random | Minus byte-rate rule | Test FA/h |
|---|---|---|---|---|---|---|
| v0 | 363 | 231 | 17.1% [10.2, 23.9] | +15.3 [8.7, 21.7] | +10.6 [3.9, 17.4] | 10.7 |
| v1 (the paper's best-performing policy) | 373 | 170 | 9.6% [4.0, 15.2] | +8.1 [2.7, 13.4] | +5.6 [−0.1, 11.1] | 7.4 |
| v2 | 215 | 156 | 24.9% [12.9, 36.6] | +23.3 [11.5, 34.7] | +19.7 [5.8, 32.4] | 8.4 |
| v3 | 190 | 200 | 14.9% [6.9, 23.1] | +13.0 [5.0, 20.9] | +6.8 [−1.1, 14.8] | 10.3 |
| v4 | 194 | 125 | 13.3% [3.7, 24.4] | +12.2 [2.2, 23.4] | +9.3 [−0.3, 20.8] | 8.2 |
| v5 | 165 | 99 | 13.7% [5.4, 21.0] | +11.9 [3.2, 19.2] | +9.7 [0.9, 16.4] | 14.8 |

Every policy is above random alarms. v1, the policy the challenge paper ranks best, is the hardest to warn on (9.6%).
The challenge documents do not say which ID is the stock WebRTC estimator, so that group could not be formed.

**Negative control and sensitivities** (IP/UDP, h = 1, fa10)

| Condition | Onsets | Warned >= 3 s | Minus random | Test FA/h |
|---|---|---|---|---|
| Primary (shift 0, drop 0.5) | 981 | 15.8% [11.8, 19.8] | +14.1 [10.2, 18.1] | 9.6 |
| Shuffled-label forest (onsets permuted across training calls) | 981 | 2.5% [2.0, 3.0] | +0.9 [0.3, 1.4] | 8.7 |
| Label shift −1 s (label later) | 979 | 17.0% [13.0, 20.9] | +15.2 [11.3, 19.1] | 9.6 |
| Label shift +1 s (label earlier) | 981 | 15.4% [11.5, 19.2] | +13.8 [10.0, 17.6] | 9.5 |
| Drop 1.0 (larger drops) | 289 | 24.4% [19.4, 29.4] | +23.2 [17.8, 28.3] | 9.6 |

What the sensitivities show:
- **Shuffled labels:** they remove almost all the warning. A residual 0.9 points over random alarms remains, against 14.1 for the model.
- **Label shift:** moving the label by a second either way changes the warned share by at most 1.2 points.
- **Larger drops:** they are warned more often (24.4%). At the 1.0 drop, recall at any lead is 46%.

**Decline start (T4 analogue)** (h = 1, fa10; share of all onsets credited with warning before the first second below
baseline − 0.25)

| Method | >= 0 s before decline | >= 1 s | >= 3 s | (>= 3 s before onset) |
|---|---|---|---|---|
| Random forest, IP/UDP | 21.6% [17.1, 26.2] | 19.6% [15.3, 24.0] | 15.3% [11.4, 19.2] | 15.8% |
| Random forest, IP/UDP + RTP | 22.2% [17.5, 26.7] | 19.8% [15.4, 24.2] | 15.2% [11.2, 19.1] | 15.9% |
| Byte-rate rule | 7.6% [6.0, 9.3] | 6.8% [5.3, 8.5] | 5.5% [4.3, 6.9] | 5.6% |
| Random alarms | 2.3% [1.9, 2.7] | 2.0% [1.6, 2.3] | 1.5% [1.1, 1.8] | 1.7% |

Measured from the first dip of 0.25 below baseline instead of the onset, the >= 3 s share falls by only 0.5 points (15.8%
to 15.3%). Most onsets have no slow decline before them (58% abrupt, step 1), so the warning is not an artefact of a
smoothed label.

**Not run (as registered).** Training on vcaml Teams and testing here was skipped, because the per-second packet and byte
counts are not defined identically in the two datasets.

**Run notes.** Stage A took 5 s. The models took 13,509 s: primary 8,354 s, shuffled 1,435 s, drop 1.0 1,045 s,
shifts 2,675 s. After the first summary, the meta file's bootstrap description was corrected from the vcaml default
("profile-level") to the block bootstrap actually used, and the summary was rebuilt. No number changed.

## Round 8: analyses prompted by an external review of the paper draft (post hoc)

All three were added after every other result had been seen, because a reviewer of the paper draft asked for them.
They were registered before running (`FINAL_EXPERIMENTS_PROTOCOL.md`, Round 8, b0a5cfa) and change no earlier verdict.
Script `v2/82_review_analyses.py`; outputs `results/final/y1_*.csv`, `y2_alarm_accounting.csv`, `y3_call_age*.csv`,
`y_review_meta.json`. Random forest, IP/UDP, h = 1 s, five draws; vcaml intervals from the profile-level bootstrap,
testbed intervals from the block bootstrap (B = 2000). **Check passed:** the rebuilt testbed scores reproduce the saved
X1 step 2 per-call results exactly, in all five draws, for the model, the byte-rate rule and random alarms
(`y_testbed_log.txt`).

### Y1. Comparison at matched realised false-alarm rates (retrospective)

**Verdict: worked.** At equal realised rates on the test calls, the model beats random alarms with a 95% CI above 0 at
2, 5 and 10 FA/h in all three datasets. The thresholds use test labels (oracle operating points). They compare rankings
at an equal rate and are not deployable.

| Data | At most (FA/h) | Model | RTP | Rule | Random | Call age | Model − random, pp | Model − rule, pp |
|---|---|---|---|---|---|---|---|---|
| Meet, lab | 2 | 6.2 | 7.6 | 0.0 | 0.4 | 0.0 | +5.8 [1.1, 13.1] | +6.2 [1.8, 13.2] |
| Meet, lab | 5 | 12.0 | 14.7 | 0.0 | 1.3 | 0.0 | +10.7 [3.2, 20.5] | +12.0 [5.1, 21.5] |
| Meet, lab | 10 | 18.2 | 20.0 | 0.0 | 1.8 | 0.0 | +16.4 [6.5, 27.6] | +18.2 [8.9, 29.0] |
| Teams, lab | 2 | 5.9 | 3.3 | 3.0 | 0.6 | 0.0 | +5.3 [2.9, 8.3] | +2.9 [−2.3, 7.9] |
| Teams, lab | 5 | 8.8 | 8.2 | 6.1 | 0.9 | 0.0 | +7.9 [4.5, 12.3] | +2.7 [−3.1, 9.0] |
| Teams, lab | 10 | 14.4 | 14.2 | 7.6 | 1.7 | 0.0 | +12.7 [7.6, 17.8] | +6.8 [−1.0, 13.3] |
| Teams, testbed | 2 | 5.7 | – | 3.1 | 0.3 | 0.0 | +5.4 [4.1, 6.7] | +2.7 [0.8, 4.4] |
| Teams, testbed | 5 | 10.5 | – | 4.5 | 1.1 | 1.1 | +9.5 [7.2, 11.6] | +6.0 [3.5, 8.7] |
| Teams, testbed | 10 | 16.1 | – | 5.8 | 2.1 | 2.4 | +14.0 [10.8, 17.1] | +10.3 [6.9, 13.7] |

- **The conclusions of the validation-budget comparison stand.**
  - The model is above chance everywhere.
  - It is above the byte-rate rule in Meet and on the testbed.
  - Against the rule, Teams in the lab is again not established: every CI includes 0, as for H2.
- **RTP minus IP/UDP (lab)** includes 0 at every rate: Meet +1.3 [−4.7, 8.2], +2.7 [−5.9, 10.5], +1.8 [−5.7, 12.2];
  Teams −2.6 [−4.7, 0.7], −0.6 [−4.4, 2.8], −0.1 [−4.0, 6.2].
- **Deviation.** Y1 also evaluates the Y3 call-age model. It was in the script before any result was seen, but it was
  not among the registered Y1 methods.

### Y2. Alarm accounting and the end of a call (descriptive)

**Verdict: worked** (computed for every cell). Model at the primary point (fa10); rates per monitored hour count every
second after the startup.

| Quantity | Meet, lab | Teams, lab | Teams, testbed |
|---|---|---|---|
| All alarms per monitored hour | 16.5 [12.4, 20.9] | 14.9 [11.2, 18.8] | 15.0 [11.9, 17.9] |
| Unmatched alarms per monitored hour | 11.2 [7.9, 14.6] | 8.9 [6.3, 11.6] | 12.4 [9.9, 14.6] |
| of which during degradation | 2.3 [1.1, 3.8] | 1.7 [0.8, 2.7] | 3.3 [2.5, 4.3] |
| False alarms per scored hour (as reported) | 9.9 [6.7, 13.2] | 8.2 [5.6, 10.9] | 9.6 [7.7, 11.4] |
| Precision, credited / (credited + false) | 38.4% | 46.2% | 22.4% |
| Credited / all alarms | 33.0% | 40.8% | 17.4% |
| Credited with >= 3 s / all alarms | 19.8% | 30.7% | 11.9% |
| False alarms in the last 11 s of a call | 13.7% | 12.8% | 8.2% |
| Scored time in the last 11 s | 36.7% | 21.3% | 5.1% |
| FA/h without the last 11 s | 13.5 | 9.0 | 9.3 |

- **Lab.** The end of a call, where the credit window runs past the data, does not inflate the reported rates. The
  model's false alarms are under-represented there, and removing those seconds raises the rate.
- **Testbed.** False alarms are somewhat over-represented in those seconds (8.2% of false alarms in 5.1% of the
  time), but the rate barely changes (9.3 against 9.6).
- **Random alarms** put 39.8%, 17.9% and 5.7% of their false alarms there, close to the time shares, as expected.

### Y3. Call-age baseline

**Verdict: partly, by the registered rule; the lab comparisons say little.** The rule asked for model − call age with a
95% CI above 0 in Meet, Teams and the testbed, at the fa10 threshold.

| Data | Model | Call age (fa10 rule) | Call age FA/h | Model − call age, pp |
|---|---|---|---|---|
| Meet, lab | 16.4% at 9.9 FA/h | 39.6% | 125.9 | −23.1 [−41.8, −7.2] |
| Teams, lab | 12.4% at 8.2 FA/h | 12.9% | 73.5 | −0.4 [−5.8, 5.5] |
| Teams, testbed | 15.8% at 9.6 FA/h | 5.6% | 17.1 | +10.2 [5.8, 14.4] |

- **Why the lab comparison is uninformative.** Every call has the same call-age score at the same age. In the short lab
  calls no validation threshold met 10 FA/h in any of the 25 fold-draws, so the rule fell back to its highest candidate
  (`y3_call_age_budget.csv`). That threshold alarms in nearly every call, at about ten times the model's false-alarm
  rate. Onsets do cluster by call age: alarming in every call at the most likely ages credits 39.6% (Meet) and 12.9%
  (Teams).
- **At equal realised rates (Y1).** Call age warns of no lab onset at 2, 5 or 10 FA/h. On the testbed it warns 0.0%,
  1.1% and 2.4%. Model − call age at 10 FA/h: +18.2 [8.9, 29.0] (Meet), +14.4 [9.2, 19.1] (Teams), +13.7 [10.0, 16.5]
  (testbed).
- **Post hoc, added after the Y3 result.** Keeping each call's call-age alarms with probability π = min(1, 10 / its
  FA/h) meets 10 FA/h in expectation and warns π times its share (exact in expectation, since whole calls are kept or
  dropped). This gives 3.1% [1.9, 4.6] (Meet), 1.8% [1.3, 2.2] (Teams) and 3.3% [2.6, 4.1] (testbed). The model exceeds
  it by +13.3 [5.7, 21.8], +10.7 [6.3, 15.6] and +12.5 [8.3, 16.6].
- **Reproducibility note.** The call-age models were refitted to save the budget flags. Scores differ from the first fit
  by at most 8e-16 (parallel summation in the forest), and no alarm differs.

### Documentation changes made for the same review (no new analysis)

- **Testbed quality score.** The paper now states how the challenge describes the score (reference-free and
  reference-based deep-learning models mapping the received streams to a mean opinion score, correlating closely with
  crowdsourced ratings) and that its time resolution, smoothing and delay are undocumented. It also calls the testbed a
  corroboration with an alternative endpoint, not a replication.
- **Conformal thresholds.** The paper states the bounded quantity: the expected per-call alarm rate, capped at 60/h,
  for calls exchangeable with the calibration calls. Per-call mean false alarms in Meet transfer were 7.2 [5.7, 8.7],
  against a pooled 19.8. "Guaranteed" is no longer used.
- **Registration.** The primary protocol is disclosed as frozen after protocol-v1 runs on the same IP/UDP data. A
  registration table with plan and result commits is in the appendix.
- **Other caveats now in the paper.**
  - The label-alignment sensitivity of the Teams RTP gain is restored: +6.6 [2.0, 10.7] at shift +2.
  - So is the Holm-surviving secondary result: +7.9 [3.2, 12.7] at 20 FA/h, h = 5.
  - Fig. 3's inclusion rule is stated: 23 of 37 Meet and 85 of 87 Teams calls with an onset.
  - So is the call-level resampling of Fig. 4's intervals.
  - The exact binomial interval for the Meet rule's zero is given.
  - Model configurations are given.
  - The cost model's equation and break-even costs are given.

## Round 9: analyses prompted by further reviews of the paper draft (post hoc)

Plans Z1-Z3 registered in `6bb3529` (preamble wording fixed in `16cc400`) and Z4 in `f13fb09`, all before running.
They were prompted by reviews of the draft and added after all other results had been seen, so they are post hoc and
change no registered verdict. Random forest on IP/UDP features, h = 1, fa10, five fold draws; lab CIs from the
profile-level bootstrap (B = 2000), testbed CIs from the block bootstrap (blocks of 100 call numbers), paired across
methods. Script: `v2/83_review2_analyses.py`; outputs in `v2/results/final/` (`z1_*`, `z2_swap.csv`,
`z3_block_size.csv`, `z4_nowcast.csv`, `z_onset_ages.csv`, `z_review2_meta.json`, logs `z_*_log.txt`).

### Z1. Threshold rule with a zero-alarm option: worked (by its registered rule)

| Comparison (zero-alarm rule) | Meet, lab | Teams, lab | Teams, testbed |
|---|---|---|---|
| Model − call age, pp | +16.4 [8.8, 24.9] | +12.4 [8.0, 17.4] | +15.8 [11.8, 19.8] |
| Model − CUSUM, pp | +16.4 [8.8, 24.9] | +11.8 [7.1, 17.0] | – |

- **Why the zero-alarm rule changes only call age.** Call age fell back to its highest candidate in 25 of 25 fold-draws
  in every dataset at 10 FA/h (lab at every budget; testbed at 5 and 10 FA/h, not at 20). Under the zero-alarm rule it
  therefore raises no alarm and warns of 0%. CUSUM and the GRU never fell back, so both rules give the same values:
  CUSUM 0.0% (Meet) and 0.6% (Teams), GRU 8.0% and 3.6%.
- **How to read it.** The zero-alarm rule was written after the Y3 call-age result had been seen. The paper keeps the
  registered rule for every comparison and reports this as a post hoc deviation that it does not count as support.
- **Audit (`z1_fallback_audit.csv`).**
  - Score store: no method fell back at 10 or 20 FA/h. Fallbacks are common at 1 and 2 FA/h; the Teams byte-rate rule
    fell back once in 25 at 5 FA/h.
  - Testbed: the random forest, byte-rate rule and random alarms never fell back at 5, 10 or 20 FA/h.
  - CUSUM and GRU refits reproduce the saved T6 test parts exactly (0 parts differ), and neither fell back.
  - Logistic regression and gradient boosting stored no thresholds. A fold-draw provably met the budget when its fa5
    and fa10 alarms differ; 217 of 350 (Meet) and 152 of 350 (Teams) main-grid fold-draws remain undetermined.
  - Not audited (budget flags not stored): S1, U1, U4, R3/W1/W2, V1, R4.
- **Deviation.** The plan required the rebuilt testbed thresholds to equal the saved ones. They differ in the last bit
  (64 thresholds, at most 3.3e-16). For the random forest no alarm changes. Call-age scores tie across all calls of
  the same age, so for call age such a difference flips the alarms of many calls (6,399 test calls with a different
  alarm in total, `z1_testbed_threshold_check.csv`). The reported testbed values therefore keep the saved Round 8
  thresholds, and the rebuild supplies only the budget flags.

### Z2. Call age kept, traffic swapped: worked

| | Meet, lab | Teams, lab | Teams, testbed |
|---|---|---|---|
| Model (own traffic) | 16.4% at 9.9 FA/h | 12.9% at 8.2 FA/h | 15.7% at 9.5 FA/h |
| Swapped traffic | 2.8% at 16.4 FA/h | 3.3% at 17.2 FA/h | 2.5% at 13.8 FA/h |
| Model − swapped, pp | +13.6 [6.0, 21.9] | +9.6 [5.0, 14.8] | +13.3 [9.2, 17.3] |
| Swapped − random, pp | +1.5 [−0.4, 3.0] | +2.0 [0.9, 3.1] | +0.8 [0.4, 1.2] |

- Recipients without a donor at least as long: 0 (Meet), 9 of 289 (Teams) and 15 of 1,500 (testbed), dropped from both
  arms, so the model row differs slightly from the primary result in Teams and on the testbed.
- With another call's traffic, call age warns of little more than random alarms, at a higher false-alarm rate than
  the model.

### Z3. Testbed bootstrap block size: worked

| Unit | Units | Model − random, pp | Model − rule, pp |
|---|---|---|---|
| Blocks of 50 | 374 | +14.1 [10.4, 17.6] | +10.2 [6.3, 13.8] |
| Blocks of 100 (registered) | 189 | +14.1 [10.2, 18.1] | +10.2 [6.1, 14.4] |
| Blocks of 200 | 95 | +14.1 [10.4, 18.1] | +10.2 [6.3, 14.1] |
| Calls | 1,500 | +14.1 [10.9, 17.4] | +10.2 [6.8, 13.4] |

Blocks of 100 reproduce `x1_step2.csv` exactly (asserted).

### Z4. Detect the present, then alarm: worked

| | Meet, lab | Teams, lab |
|---|---|---|
| Frame-rate estimate, mean absolute error | 1.0 fps | 1.7 fps |
| Detector warned >= 3 s | 0.0% at 3.8 FA/h | 3.8% [1.3, 6.9] at 6.2 FA/h |
| Model − detector, pp | +16.4 [8.8, 24.9] | +8.6 [3.5, 14.1] |
| Detector − random, pp | −1.3 [−3.2, 0.0] | +2.6 [0.0, 5.7] |

- The detector never fell back (0 of 25 fold-draws in each application).
- Caveats, stated in the paper:
  - It runs at fewer false alarms than the model, so part of the gap may be calibration.
  - In Meet it is weak partly by construction: an alarm on a falling estimate can come 3 s ahead only when the decline
    starts at least that early.

### Paper changes made for the same reviews (no new analysis)

- Call age is described as a partly controlled confounder throughout. The failed registered lab check and the testbed
  check at unequal rates are stated in Sec. VI-A.
- Related work:
  - Gurses et al. are moved to QoE estimation (Google Meet, same-second classification; full text checked by the
    authors).
  - Encrypted-streaming work is added (Mazhar and Shafiq; Requet; Bronzino et al.; MacMillan et al.).
- The paper:
  - is framed as a measurement;
  - adds a scale paragraph;
  - replaces the registration table with a paragraph on the primary claim and multiplicity;
  - moves sensitivity analyses to an appendix table;
  - drops the cost-benefit appendix.
- The analyses suggested by the reviews but not run: a call-age-stratified analysis and a curve of the warned share
  against the drop threshold (stated as a limitation).

## Registration record (moved from the paper's appendix)

For each group of analyses, the commit that registered its plan and the commit that added its results (dates in
November 2026). The paper's Appendix G points here.

| Analyses | Plan | Results | Status |
|---|---|---|---|
| Primary endpoint and hypotheses; ablation, transfer, sensitivity runs | `45eb131` (12th) | `e5de7fd`, `161fffe`, `beaed5d`, `f7af3ea` | registered before its runs, after exploratory runs under an earlier protocol on the same IP/UDP data |
| Event study, matched-rate curves, recalibration | `beaed5d` (12th) | `a6b6dbf`, `c8d9389`, `324a7b8` | exploratory, plan before running |
| Cluster bootstrap, operating curve, negative controls | `98020e0` (17th) | `324a7b8` | registered; one control amended post hoc (`5ecb9ab`) |
| Decline start, per-onset precedence | `e0d70bf` (17th) | `324a7b8` | registered |
| Temporal baselines, model families | `c620cef` (17th) | `324a7b8` | registered; model families exploratory |
| Error analysis, stratification, labelled target calls | `42c9d3f` (17th) | `324a7b8`, `62ef1bb` | registered |
| Low budgets, observation limit, label-free calibration, history, baseline floor | `51dc813` (17th) | `042f089`, `570e1ce` | registered; deviation to a random 600-call sample of the emulated set logged (`5d19253`) |
| Receiver statistics, adaptation, out-of-bag thresholds | `d2a4082` (18th) | `9962bda` | registered; adaptation description post hoc |
| Visibility, equivalence, operator view, shift, cost, real-world captures | `58b07cc`, `db38e80` (18th) | `d030793`, `ac4eacb` | registered |
| Conformal thresholds, queue model, unlabelled adaptation, cost-benefit | `1820fb1`, `ec54a7a` (20th) | `33a4824`, `f68e552`, `eff7707` | registered |
| Testbed feasibility; testbed warning | `27b8020`, `3fe3b42` (20th) | `a55b62a`, `845c4d9` | registered; feasibility before any label was read, warning before any feature or model |
| Matched rates, alarm accounting, call age (paper App. D) | `b0a5cfa` (21st) | `cb920e7` | post hoc, after all other results |
| Zero-alarm threshold rule, call age with traffic swapped, testbed block size, detect-the-present baseline (Round 9) | `6bb3529`, `16cc400`, `f13fb09` (24th) | the commit that adds the Round 9 section above | post hoc, after all other results |
