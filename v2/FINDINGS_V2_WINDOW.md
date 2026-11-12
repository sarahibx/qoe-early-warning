# Protocol v2, corrected window: findings (2026-10-19)

All numbers are **SCRATCH**: single draw (draw 0), random forest, valF1 threshold. Nothing was tuned, and no five-draw rerun was done. The full grid is in [scratch/grid/grid_table.md](scratch/grid/grid_table.md); the raw outputs are in `scratch/grid/<label>_<window>/`.

**Corrected window (now the v2 default).** An alarm on row s is credited at horizon h if s + h + 1 ≤ t ≤ s + wmax + 1 (`--wmax`, default 10). The training target uses the same rule. One-to-one matching (earliest unused alarm per onset) and the 5 s cooldown are kept. Delivered warning = t − s − 1 − 0.083 s. The exact-second rule is behind `--window exact`, the old window behind `--window v1`.

**Diagnostic grid.** Random-forest F1 at h = 1 / 3 / 5. Webex with the received label (14 calls with an onset) is descriptive: point estimates only.

| App | decoded, v1 | decoded, corrected | decoded, exact | received, v1 | received, corrected | received, exact |
|---|---|---|---|---|---|---|
| Meet | .58 / .36 / .33 | .45 / .34 / .24 | .03 / .04 / .01 | .51 / .41 / .24 | .47 / .36 / .16 | .03 / .02 / .02 |
| Teams | .36 / .26 / .22 | .30 / .27 / .24 | .04 / .02 / .04 | .37 / .34 / .25 | .35 / .30 / .24 | .05 / .04 / .04 |
| Webex | .32 / .30 / .28 | .39 / .33 / .26 | .04 / .02 / .02 | .29 / .26 / .14 | .27 / .18 / .07 | .00 / .03 / .00 |

Received label with the corrected window, h = 1: recall 29/45 (Meet), 64/132 (Teams), 8/21 (Webex). False alarms per hour (masked hours excluded / strict): 24.3/26.4, 51.7/56.1, 10.2/13.9. RF − vr_ F1: +0.41 [0.31, 0.51] on Meet, +0.22 [0.17, 0.28] on Teams, +0.24 on Webex (descriptive).

**Where the drop came from: the window, not the label.**
- **Exact window:** F1 collapses to 0.00–0.05 under both labels, and its RF − vr_ CIs include 0 in 11 of 18 cells. Crediting one row only was what caused the earlier drop.
- **Label effect** (received − decoded, corrected window, h = 1): Meet +0.02, Teams +0.05, Webex −0.12 (descriptive).
- **Window effect** (corrected − v1, h = 1): decoded label Meet −0.13, Teams −0.06, Webex +0.07; received label −0.04, −0.02, −0.03.
- **Your expectation** that corrected h = 1 sits a little below v1 h = 1 holds in 5 of 6 label-and-app cells. The two that don't fit: decoded Meet falls by more than "a little" (30/48 vs 36/48 warned; v1 credited 10 zero-warning alarms there), and decoded Webex is higher.

**Stop condition: not triggered.** With the received label and the corrected window, the RF − vr_ CI is clear of 0 at every h on Meet and Teams:

| App | h = 1 | h = 3 | h = 5 |
|---|---|---|---|
| Meet | +0.41 | +0.31 | +0.12 [0.06, 0.19] |
| Teams | +0.22 | +0.19 | +0.15 |

**Delivered warning** (received label, corrected window). Shares are of all onsets; the vr_ mean is over 100 seeds and given in brackets; differences are RF − vr_.

| App | h | warned ≥ 3 s | RF − vr_ | warned ≥ 5 s | RF − vr_ | median delivered |
|---|---|---|---|---|---|---|
| Meet | 1 | 19/45 (vr_ 2.3) | +0.37 [0.24, 0.53] | 13/45 (vr_ 1.4) | +0.26 [0.14, 0.42] | 4.9 s |
| Meet | 5 | 13/45 (vr_ 2.8) | +0.23 [0.11, 0.36] | 9/45 (vr_ 2.3) | +0.15 [0.05, 0.26] | 6.9 s |
| Teams | 1 | 52/132 (vr_ 17.6) | +0.26 [0.18, 0.34] | 42/132 (vr_ 12.1) | +0.23 [0.16, 0.30] | 6.9 s |
| Teams | 5 | 64/132 (vr_ 28.2) | +0.27 [0.18, 0.35] | 53/132 (vr_ 23.2) | +0.23 [0.15, 0.30] | 6.9 s |
| Webex (descriptive) | 1 | 6/21 (vr_ 0.8) | — | 2/21 (vr_ 0.5) | — | 3.9 s |
| Webex (descriptive) | 5 | 8/21 (vr_ 2.1) | — | 7/21 (vr_ 1.7) | — | 7.4 s |

"At least 3 s" is literal: 3 s or more after the 0.083 s processing time, so w = t − s − 1 ≥ 4. The h = 3 rows and the full distributions per app and h are in `grid_delivered.csv` and `delivered_shares_<app>.csv`.

**Zero-warning count (v1).** Credited onsets whose alarm sat on row t − 1 (h = 1) gave 0 s of warning; the alarm arrives 0.083 s after the onset second has begun.
- **Reported v1 results** (`../results`, random forest, valF1, h = 1): 65 of 490 credited onsets over five draws (Meet 37/128, Teams 25/280, Webex 3/82); draw 0 alone: 13 of 105 (8/29, 5/56, 0/20).
- **The same problem at h = 3 and h = 5:** v1 credited row t − h, which gives h − 1 s of warning. Five-draw counts: 38 of 414 credited onsets at h = 3 and 64 of 375 at h = 5.
- Counts per draw, rule and model are in `results/v1_zero_warning.csv`.

**Code.**
- `20` now reports delivered warning against vr_ for every rule and h. Its reproduction check against `05` matches 21 of 21 rows per app, and its delivered shares equal `05`'s on all 30 rows per app.
- `21` reports the same shares (kind `dw`) with draw-mean CIs and differences against vr_.
- Report builders `06` and `07` (v2 copy): a cell with fewer than 20 calls containing an onset shows counts and point estimates only — CIs removed, comparison columns blanked, "(descriptive)" note. This applies to Webex with the received label (14 calls); Webex with the decoded label has 21.

**Tests.** `python -m unittest discover -s tests` (from `v2/`): **51 pass**. They cover the corrected window (rows t − h − 1 and t − 11 credited, t − h too late, t − 12 too early, one alarm never credited to two onsets, `--wmax`), the exact and v1 flags, the delivered-warning summary, the vr_ control and the descriptive rule. The received + exact grid cells are byte-identical to the earlier smoke run, so the refactor of the vr_ control changed no number.

**Not done.** The five-draw rerun, the `--wmax 5` side check, and v2 report prose (`07` writes `FINAL_REPORT_v2.md` from the v1 template).
