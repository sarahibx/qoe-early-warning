# Results timeline

What every published version of the results was, why it was replaced, and where it is kept. Detailed
change notes are in `CHANGELOG.md`; this file is the ordered overview for revising results later.
Fixed across all stages: event definition (fps <= 0.6 x median of the last 10 non-degraded seconds for
>= 2 s, first 10 s skipped, baseline >= 10 fps), warning window h <= t - s <= 10, in-lab data only.

Headline used throughout: h = 1, valF1 threshold, event-F1 [95% call-level bootstrap CI] @ false alarms/h.

| Stage | Date | What defined it | Meet | Teams | Webex | Kept in |
|---|---|---|---|---|---|---|
| 0 | 10-05 | Parser fixes; five random 60/20/20 splits (`03_baselines.py`) | superseded | superseded | -- | `archive/results_frozen_combined/baselines_*` |
| 1 | 10-15/16 | Grouped 5-fold CV (`05_cv_eval.py`), fold-builder fix; scoring not one-to-one | RF 0.69 | -- | -- | not kept (overwritten) |
| 2 | 10-16 | One-to-one scoring + 0.8 x recovery mask; shift 0; both directions mixed (direction never detected); `framesPerSecond` labels | RF 0.50 [0.39, 0.60] @ 18 (HGB 0.54); 60 onsets | 0.22-0.25 (tie); 69 onsets | 2 onsets, out | `archive/results_frozen_combined/` |
| 3 | 10-16 | Hashed-client direction fix, downlink only; counter labels with MEAN sample spacing; calibrated shift +1; Webex back in | RF 0.43 [0.33, 0.52] @ 23; 74 onsets | RF 0.31 [0.26, 0.37] @ 61; 136 | LR 0.34 [0.22, 0.44] @ 11; 44 | `archive/results_frozen_counter_meandt/` |
| 4 | 10-16 | Counter labels with REAL per-sample spacing (`counter_dt`), missing seconds NaN; recalibrated (+1 s still) | RF 0.50 [0.39, 0.60] @ 19; 48 onsets | RF 0.33 [0.27, 0.39] @ 48; 125 | RF 0.30 [0.21, 0.39] @ 28 / LR 0.30 @ 21; 27 | `archive/results_frozen_counter_dt_primary/` (primary CV only, with code snapshot) |
| 5 | 10-16 | Stage 4 + downstream reruns; headline now the **mean across five fold draws** (range, CI of the mean) | RF 0.45 (0.36-0.50) [0.35, 0.54] | RF 0.32 (0.29-0.33) [0.27, 0.37] | HGB 0.34 (0.29-0.36) [0.25, 0.43]; RF 0.32 | `results/` (current), `FINAL_REPORT.md` |

## Stage notes

**Stage 0 -> 1.** `_labels_from_webrtc_json` matched no stats before 10-05 (substring bug); fixed and sample
times interpolated. Random splits replaced by grouped CV because random splits put the same impairment
profile in train and test. A fold-builder bug (one fold took all event-free groups) invalidated the first
Teams run; it was discarded.

**Stage 1 -> 2 (first change to every number).** `score_call` was not one-to-one (one alarm could credit
several onsets, duplicates ignored); I had wrongly stated it was. Meet RF 0.69 -> 0.56 from the matching
rule, -> 0.50 from the recovery mask. Budgets 5/10/20 FA/h, rate-matched random baseline, paired differences.
Shift sensitivity (stage-2 labels) Meet RF 0.50 / 0.40 at shift 0 / 1.

**Stage 2 -> 3 (second change to every number).** Two validity problems found together:
(a) IP addresses are hashed, so the client was never identified and every packet counted as downlink;
the client is now the address in the most packets, with a peer-count tie-break against relays, validated
against the label bitrate (downlink best-lag correlation 0.60 / 0.95 / 0.93 on packets vs uplink 0.42 /
0.34 / 0.28). (b) Chrome omits `framesPerSecond` in some seconds and the parser slid later samples earlier,
deleting freezes; labels switched to diff(`framesDecoded`) / mean spacing. Label offset calibrated per app
(+1 s for all). Webex rose from 2 to 44 onsets and passed the >= 20 calls-with-an-onset rule.

**Stage 3 -> 4 (third label change).** The onset sanity check (`18_onset_sanity.py`) showed that dividing by
the MEAN spacing creates spurious onsets when a stats sample is late: only 3 of Meet's 27 new onsets survive
the real spacing, and new onsets showed no downlink packet drop. Labels now use each sample's real spacing
(known for ~99% of samples); a second without a sample is NaN, never 0 fps (`tests/test_labels.py`).
Re-audit at shift 1: Meet 48 onsets / 38 calls, Teams 125 / 81, Webex 27 / 21 (stays in, just above the
pre-set rule). Gallery of 20 random onsets per app: about 17 / 20 genuine for Meet and Teams; Webex mostly
freezes with catch-up spikes. Recalibration: still +1 s for every app (Teams 92%, Webex 96%, Meet 54% of
calls exactly at +1). Primary CV: every app moved within the stage-3 CI (Meet +0.07, Teams +0.02, Webex -0.04).

**Stage 4 -> 5 (no change to the primary numbers).** Every downstream analysis rerun on the stage-4 labels;
new: lead-time shares against rate-matched random (the median lead turned out uninformative), the impairment
split (gradual-vs-step difference not established), and five fold draws for every app. Stages 1-4 report fold
draw 0 only; for Meet RF that draw is the best of five (0.50 vs mean 0.45), so from stage 5 the headline is the
five-draw mean with its range, and stage rows above are draw-0 numbers. The secondary analyses (variants,
shifts, estimator, transfer, impairment split) were then rerun over the same five draws; feature importance and
the Teams recovery-tail check stay single-draw. Three draw-0 claims were withdrawn: the small Meet shift 0 -> 1
step (five-draw: 0.54 -> 0.45), the Teams loss effect (0.25 vs 0.49 -> 0.39 vs 0.46, sign unstable) and the RF
pooling gain for Meet (+0.07 -> +0.01). The primary numbers did not change.

## Comparing stages

Stages differ in labels, direction and alignment at once, so differences between stage rows are not effects
of any single change. Within-stage comparisons (models, variants, shifts) are the valid ones. Onset counts
differ by stage because the labels differ; the F1 denominators therefore differ too.

## Reproducing

- Stage 2: current code, `--variant combined` (original labels, no client identification, cache `<cache>`).
- Stage 3: no CLI switch; the mean-spacing mode remains in `qoe_common` as `labels="counter"` (caches
  `<cache>_<variant>_meandt`). The stage-3 code was not snapshotted separately (no git commits).
- Stage 4: the code copy in `archive/results_frozen_counter_dt_primary/code/`, checksums in its `SHA256SUMS`.
