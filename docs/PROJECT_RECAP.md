# Project recap: what we did and what we found

Date: 2026-10-16 (stage 5). A plain-language account of the whole project, in order, with the current
results. The detailed version is `FINAL_REPORT.md` (every table generated from `results/`). Every change is
logged in `CHANGELOG.md`; every version of the results, and where it is frozen, is in `TIMELINE.md`.

## 1. The question

Can someone who sees only the **size and timing** of encrypted video-call packets warn **1, 3 or 5 seconds
ahead** that the received frame rate is about to drop sharply?

- **Onset:** fps <= 0.6 x baseline for at least 2 consecutive seconds. Baseline = median fps of the previous
  10 non-degraded seconds; first 10 s ignored; baselines under 10 fps excluded.
- **Valid warning:** an alarm at s counts for an onset at t if h <= t - s <= 10; 5 s cooldown after an alarm;
  one alarm credits at most one onset.
- **Metrics:** event F1, recall, false alarms per monitored hour, share of onsets warned >= x s ahead.
- **Data:** vcaml in-lab (Meet, Teams, Webex). Real-world clips are too short (section 6).
- **Rules:** no invented numbers; never tune on test; split by impairment profile; report counts; log every
  change; data and caches outside the OneDrive folder (`Downloads\vcaml_data`, `Downloads\vcaml_cache*`).

## 2. How we got here (five stages)

| Stage | What changed | Meet RF h = 1 F1 |
|---|---|---|
| 0 | Parser fixes, five random splits | superseded |
| 1 | Grouped 5-fold CV; scoring was not one-to-one (my error) | 0.69 |
| 2 | One-to-one scoring, recovery mask | 0.50 (both directions mixed, original labels) |
| 3 | Found hashed IPs had hidden the packet direction; found the fps label dropped seconds; calibrated a +1 s label offset; Webex back in | 0.43 |
| 4 | Found the counter label divided by the *mean* sample spacing (late samples looked like drops); now uses each sample's real spacing | 0.50 |
| 5 | All downstream analyses rerun; lead time vs random; impairment split; headline = mean of five fold draws | 0.45 (range 0.36-0.50 across 5 draws) |

Stages 1-4 are single fold draws (draw 0); for Meet that draw turned out to be the highest of five.

Stages 2, 3 and 4 each changed every number; all are frozen (`archive/results_frozen_combined/`,
`archive/results_frozen_counter_meandt/`, `archive/results_frozen_counter_dt_primary/`). Before stage 4's rerun the labels were
re-audited: onsets per app counted, 20 onsets per app plotted and checked by eye, missing seconds kept missing
(never 0 fps), a unit test with jittered sample spacing added, the Webex inclusion rule re-applied, and the
label offset recalibrated (still +1 s for every app).

## 3. Data and labels now

- 889 of 893 in-lab calls build. At the calibrated shift: **Meet 48 onsets in 38 calls, Teams 125 in 81,
  Webex 27 in 21**. Webex just passes the >= 20 calls-with-an-onset rule set in advance.
- **Direction:** the client is the hashed address in the most packets (relay tie-break by peer count).
  Downlink tracks the label's packet rate far better than uplink (median best-lag correlation 0.64 / 0.96 /
  0.94 vs 0.42 / 0.34 / 0.30). Meet is the least certain (52 calls where downlink does not beat uplink).
- **Labels:** fps = frames decoded since the last stats sample / that sample's real spacing (known for ~99%
  of samples), on a 1 Hz grid; seconds with no sample are missing.
- **Gallery check:** about 17 of 20 sampled onsets look genuine for Meet and Teams. Webex onsets are mostly
  freezes with catch-up spikes, and its downlink packet rate does not drop in the onset second.

## 4. Main results (downlink features, h = 1, threshold = best F1 on validation)

Every number is the **mean across five fold draws**, then (range across draws) and [95% bootstrap CI of the
mean]. One draw's bootstrap CI alone understates the uncertainty, because the fold assignment moves the result.

| App | Best model | F1 | False alarms/h | Recall @ 20 FA/h | Rate-matched random F1 |
|---|---|---|---|---|---|
| Meet | random forest | 0.45 (0.36-0.50) [0.35, 0.54] | 20.3 | 0.49 (0.44-0.58) [0.35, 0.67] | 0.04 |
| Teams | random forest | 0.32 (0.29-0.33) [0.27, 0.37] | 53.6 | 0.18 (0.16-0.21) [0.13, 0.27] | 0.10 |
| Webex | gradient boosting | 0.34 (0.29-0.36) [0.25, 0.43] | 17.9 | 0.65 (0.56-0.70) [0.47, 0.86] | 0.02 |

- **Meet:** random forest beats logistic regression (+0.16), the traffic rule (+0.26) and, narrowly, gradient
  boosting (+0.05 [+0.00, +0.10]).
- **Teams:** weak; every method averages 0.25-0.32, at 42-96 false alarms/h. RF and gradient boosting tie; RF
  beats the traffic rule (+0.07) and, barely, logistic regression (+0.04).
- **Webex:** a signal exists, but on 27 onsets; the three models (0.30-0.34) are not separable; all beat the
  traffic rule by 0.21-0.25.
- **Longer horizons are harder:** RF 0.45 / 0.27 / 0.23 at h = 1 / 3 / 5 (Meet); 0.32 / 0.25 / 0.21 (Teams);
  0.32 / 0.31 / 0.28 (Webex).
- The detailed per-app tables in the report are for fold draw 0. The secondary analyses (variants, shifts,
  estimator, transfer, impairment split) are five-draw means too; only feature importance and the Teams
  recovery-tail check are single-draw (draw 0), and they are labelled so.

## 5. The warning-budget question

- **The median lead (4-6 s) is not evidence.** Random alarms at the same alarm count also have median leads
  of 3-7 s. What counts is the share of onsets warned ahead:

  | RF, valF1 threshold (mean of 5 draws, range) | warned >= 2 s | >= 3 s | >= 5 s |
  |---|---|---|---|
  | Meet (20 FA/h) | 0.38 (0.33-0.44); random 0.04 | 0.30 (0.25-0.38); 0.04 | 0.22 (0.21-0.25); 0.02 |
  | Teams (54 FA/h) | 0.41 (0.34-0.50); 0.13 | 0.36 (0.30-0.42); 0.12 | 0.26 (0.19-0.31); 0.09 |
  | Webex (20 FA/h) | 0.59 (0.44-0.74); 0.04 | 0.57 (0.41-0.70); 0.04 | 0.48 (0.26-0.63); 0.03 |

  All RF differences from random exclude 0. At the 20/h validation budget (realised 13-15/h) the shares at
  >= 3 s fall to 0.25 (Meet), 0.13 (Teams) and 0.45 (Webex).
- **Impairment type:** onsets concentrate in high-latency (Meet 39 of 48) and low-throughput (Teams 73 of
  125, Webex 23 of 27) profiles (five-draw means from here on). No loss effect is established: Teams calls
  with loss are warned 0.39 vs 0.46 without, and the difference changes sign across draws (draw 0 alone had
  suggested 0.25 vs 0.49). **Gradual vs step is not established:** the fps-based rule cannot split Meet (45
  of 48 onsets "gradual"); the traffic-based rule, which is partly circular, gives Meet gradual onsets longer
  warnings in every draw (0.41 vs 0.10 at >= 3 s); in Webex step onsets do better (0.67 vs 0.46, 14 / 13
  onsets). The profile ids are fixed per-call settings, so they cannot tell step from gradual.

## 6. Checks and side experiments

- **Real-world data:** no clip reaches 30 s and clips are not contiguous, so the onset rule cannot fire.
- **Event-definition sweep:** Meet/Teams have onsets under every variant; Webex drops below 20 calls with an
  onset under 3 s persistence or a fixed 15 fps rule.
- **Alignment (five-draw means):** Meet RF 0.54 / 0.45 / 0.36 at label shift 0 / 1 / 2; Teams 0.36 / 0.32 /
  0.30; Webex 0.32 / 0.32 / 0.31. Meet moves about 0.09 per second of misalignment.
- **Recovery-tail onsets** (10 Meet, 16 Teams): dropping them costs Meet about 0.03-0.05 on average over five
  fold draws; Teams ~0.02.
- **Direction variants (five-draw means):** uplink-only is clearly worse (Meet 0.22, Webex 0.14, Teams 0.24 vs
  0.45 / 0.32 / 0.32 downlink); adding uplink to downlink changes F1 by -0.01 to +0.03.
- **Estimator baseline (five-draw means):** estimating fps first and alarming on the estimate loses to the
  direct model on Meet (-0.18 fixed rule, -0.19 tuned score at h = 1), on Teams against the fixed rule (-0.09;
  the tuned score ties) and on Webex at h = 3 and 5.
- **Feature importance (Meet, single draw):** packet/byte rates and inter-arrival times carry the signal;
  packet size does not matter; no single family is indispensable for RF.
- **Transfer (five-draw means):** Teams -> Meet fails (RF -0.22, CI excludes 0, every draw); Meet -> Teams loses
  less (RF -0.05, CI includes 0; HGB -0.09, CI excludes 0); pooling both apps gives no clear gain (RF on Meet
  +0.01; draw 0 alone had shown +0.07).
- **Precursors:** Meet and Teams packet/byte rates fall and inter-arrival times rise in the last 3 s before
  an onset; Webex shows no drop.
- **Traffic rule:** its largest byte drops are almost all in calls without onsets, so it recalls nothing at
  low false-alarm rates.
- **External note (not reproduced):** in 24 Microsoft sample calls, network signs led the quality drop by
  only 0.2-0.6 s.

## 7. Corrections (all disclosed in the report)

| What was wrong | Effect |
|---|---|
| Label parser matched the wrong field; `best_lag` crashed on short calls | Fixed before any result |
| Teams CV folds unbalanced (9/11/11/11/249) | First Teams run discarded |
| Scoring was not one-to-one (I had wrongly said it was) | Meet 0.69 -> 0.50 |
| Hashed IPs: direction never detected; fps label dropped seconds; no alignment | Meet 0.50 -> 0.43; Webex entered |
| Counter label used the mean sample spacing | Onsets 74/136/44 -> 48/125/27; Meet 0.43 -> 0.50 |
| Median lead quoted as evidence of warning | Withdrawn; shares vs random used instead |
| Headline was a single fold draw (draw 0, the best of five for Meet) | Headline is now the five-draw mean with range |
| Secondary analyses were single draws | Rerun over five draws; three draw-0 claims withdrawn (small shift 0 -> 1 step for Meet, Teams loss effect, RF pooling gain for Meet) |
| Teams traffic rule "beating" the models | Was a tie; withdrawn |
| RTP-feature comparison | Dropped (RTP usable in almost no call) |

## 8. Limitations

- Small samples (48 / 125 / 27 onsets); Webex rests on 21 calls and only 2 s event definitions.
- Fold-draw spread is large for Meet (RF 0.36-0.50) and Webex (0.29-0.38); five draws is still few, and the
  secondary analyses use one draw.
- One dataset, in-lab, fixed per-call impairment settings; profile meanings are inferred.
- Meet's direction and alignment are the least certain.
- A missing label second breaks the 2 s persistence (frequency not measured).

## 9. Where things are

| File | What |
|---|---|
| `FINAL_REPORT.md` | Full report (built by `v1/07_build_report.py` from `v1/report_src/FINAL_REPORT.template.md`) |
| `TIMELINE.md` | Every version of the results, what defined it, where it is frozen |
| `CHANGELOG.md` | Every change to definitions, parsers, scoring and scripts |
| `v1/results/` | Current outputs: `multidraw_<app>.csv` = headline (five-draw mean, range, CI); `cv_in_lab_<app>_shift1_*` = draw-0 detail; `var_up/`, `var_both/`, `repeats5/`; `lead_*`, `impairment_split_*` |
| `archive/results_frozen_*` | Frozen earlier stages (stage 4 includes a code snapshot and checksums) |
| `v1/tests/`, `v2/tests/` | 25 and 85 unit tests (`python -m unittest discover -s tests -v`, run inside `v1/` or `v2/`) |
| `PROGRESS_REPORT.md`, `archive/results_frozen_combined/baselines_*` | Old, superseded |
