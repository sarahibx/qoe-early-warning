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
