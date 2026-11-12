# Protocol v2: findings (2026-10-19)

> Later the same day: the horizon rule below is now `--window exact`; the v2 default is the corrected window (s + h + 1 ≤ t ≤ s + 11). See [FINDINGS_V2_WINDOW.md](FINDINGS_V2_WINDOW.md): the diagnostic grid confirms that the drop came from the window, not the label.

Code: `v2/` (v1 kept in the main folder; v1 behaviour behind `--label decoded` / `--window v1`). In-lab calls: Meet 299, Teams 291, Webex 299.

**E11 received-frame label.** fps = delta framesReceived / real sample spacing on the same video track; same grid and missing-sample rules (the grid is identical to the decoded label's on every call). Calibration, the same bitrate-vs-bytes method as v1: the best lag is still **+1 s** for every app, so the +1 s shift stands.

| App | Calls | Best-lag distribution (lag: calls) | At +1 |
|---|---|---|---|
| Meet | 299 | -5:6, -4:2, -3:6, -2:1, -1:3, 0:5, **+1:161**, +2:62, +3:21, +4:16, +5:16 | 53.8% |
| Teams | 289 | 0:9, **+1:266**, +2:14 | 92.0% |
| Webex | 280 | -1:1, 0:3, **+1:270**, +2:5, +5:1 | 96.4% |

Agreement with the decoded label (shift +1, primary event definition), Meet / Teams / Webex:
- Onsets: received 45 / 132 / 21; decoded 48 / 125 / 27.
- Matched within ±1 s: 35 / 80 / 16.
- Onsets only one label has: decoded-only 13 / 45 / 11; received-only 10 / 52 / 5.
- Per-second correlation: pooled 0.989 / 0.915 / 0.871; median per call 0.84 / 0.61 / 0.35.
- **Flag:** only 14 Webex calls have a received-label onset, which is below the pre-set rule of at least 20 calls with an onset (the decoded label gives 21). I have not acted on this; it is your call.

**E12 horizon rule.** An alarm on row s is credited at horizon h only for an onset at t = s + h + 1, and the training target uses the same rule. One-to-one matching and the 5 s cooldown are kept. Each alarm also reports delivered warning = lead − 1 − 0.083 s = h − 0.083 s. The new tests check that row t−h−1 is credited, rows t−h and t−h−2 are not, and one alarm cannot be credited to two onsets.

**E8.** The primary control `vr_random_forest` fires random scores at the model's alarm count on the validation fold, with the same cooldown, averaged over 100 seeds (per-seed spread in `*_vr_seeds.csv`). The test-count control `rm_` is kept as the second control.

**E5.** Group counts: Meet 299 groups of 299 calls, Teams 291 of 291, Webex 299 of 299. Calls per group: median 1, max 1. Every group holds one call, so the group bootstrap **equals the call bootstrap**; a unit test confirms the resamples are identical.

**Smoke run — SCRATCH, not results.** Draw 0, random forest, received label, v2 window, valF1 threshold. FA/h is given both ways: excluding masked hours / strict (all unmatched alarms over all monitored hours).

| App (onsets) | h | Recall n/N | F1 [95% CI] | FA/h | FA/h strict | vr_ F1 | RF − vr_ F1 [CI] |
|---|---|---|---|---|---|---|---|
| Meet (45) | 1 | 4/45 | 0.027 [0.006, 0.054] | 121.8 | 128.1 | 0.011 | +0.016 [−0.005, 0.042] |
| | 3 | 4/45 | 0.016 [0.004, 0.034] | 215.0 | 212.9 | 0.011 | +0.005 [−0.008, 0.022] |
| | 5 | 3/45 | 0.017 [0.000, 0.038] | 149.9 | 145.4 | 0.009 | +0.008 [−0.009, 0.030] |
| Teams (132) | 1 | 12/132 | 0.046 [0.021, 0.073] | 116.8 | 124.1 | 0.017 | +0.030 [0.005, 0.055] |
| | 3 | 11/132 | 0.041 [0.019, 0.064] | 123.3 | 132.0 | 0.018 | +0.022 [0.002, 0.045] |
| | 5 | 10/132 | 0.041 [0.018, 0.068] | 108.1 | 118.3 | 0.016 | +0.025 [0.003, 0.050] |
| Webex (21) | 1 | 0/21 | 0.000 | 12.1 | 13.9 | 0.002 | −0.002 [−0.003, −0.001] |
| | 3 | 3/21 | 0.028 [0.000, 0.059] | 62.6 | 66.1 | 0.003 | +0.025 [−0.001, 0.054] |
| | 5 | 0/21 | 0.000 | 181.6 | 182.8 | 0.001 | −0.001 [−0.003, −0.000] |

- **Recall is about 0.07–0.14 everywhere,** and the valF1 threshold lands at more than 100 false alarms per hour on most rows. The v1 smoke run at h = 1 (decoded label, v1 window) had recall 36/48, 61/125 and 19/27.
- **Against the random control:** only Teams beats it, with the CI excluding 0 at every h. Meet's CIs include 0, and on Webex the model sits at or below the control.
- **Budget rules (fa5/fa10):** recall is 0/45 on Meet and 0/21 on Webex, and 1–3 of 132 on Teams.
- Nothing was tuned.
- The drop mixes the label change and the window change, and I have not separated the two. Because about 60–78% of onsets match between the labels, the window is the more likely cause, but that has not been measured. A `--label received --window v1` run would separate them.

**Tests.** `python -m unittest discover -s tests` (from `v2/`): **35 pass**. This includes the new `test_window_v2.py`, `test_label_received.py` and `test_bootstrap_v2.py`; the v1 scoring tests run pinned to `--window v1`.

**Not yet adapted to v2.** The lead-time shares in `20`/`21` (under v2 every credited lead is h + 1) and the report builders `06`/`07`. Outputs: label check in `v2/results/label_v2_*`, smoke run in `v2/scratch/smoke/`.
