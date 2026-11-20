# Early-warning benchmark: video frame-rate drops from passive network traffic

Version 0.1.0 (not released). Task definition: [TASK.md](TASK.md). Licence: not yet chosen, see [LICENSE](LICENSE).

A passive observer sees only the IP/UDP headers of a video call's downlink. Can it warn before the received frame
rate drops? This folder fixes the task (calls, labels, onset rule, scoring rule, folds, budgets) and evaluates any
model's scores the same way. The paper's numbers below were produced by the same command.

## Three commands

```bash
pip install -r benchmark/requirements.txt                    # Python 3.13
python benchmark/prepare.py --dest <folder outside the repo>  # download (SHA-256 checked) and build the data
python benchmark/examples/logreg.py --app meet                # train the example, write its scores, evaluate
```

`prepare.py` downloads 200 MB and builds the features once (a few minutes). The example prints the standard
table:

```
budget       warned >= 3 s (%)            recall (%)                FA/h  median warning (s)
     2        0.9 [ 0.0,  2.3]      1.8 [ 0.4,  3.5]    0.9 [ 0.3,  1.6]                3.92
     5        4.4 [ 0.4,  9.7]      8.9 [ 3.6, 15.1]    5.9 [ 3.7,  8.4]                3.42
    10        8.9 [ 2.8, 16.5]     17.3 [ 9.7, 25.8]   10.8 [ 7.8, 14.1]                3.92
    20       14.2 [ 6.0, 23.5]     28.0 [18.3, 38.5]   16.2 [12.1, 20.9]                3.92
```

## Evaluate your own model

1. For each draw r (0-4) and fold k (0-4), train on the calls of the other three folds of `folds.csv` (never on
   folds k and k + 1).
2. Score every second of every call in folds k (test) and k + 1 (validation).
3. Write a CSV with columns `draw, fold, call_id, second, score` (optionally `horizon`) and run

```bash
python benchmark/evaluate.py --scores my_scores.csv --app meet [--horizon 1] [--out table.csv]
```

The threshold for each fold is chosen on its validation calls only, at budgets of 2, 5, 10 and 20 false alarms per
hour. The primary endpoint is the share of onsets warned at least 3 s ahead at 10 FA/h, h = 1. Intervals are
profile-level bootstrap 95% intervals of the five-draw mean. Readers for the labels, onsets, masks, folds and features
are in `qoe_bench/data.py`; `training_targets` gives the targets matching the scoring rule.
[examples/logreg.py](examples/logreg.py) is a complete model in under 30 lines.

## Reference results (share warned >= 3 s at 10 FA/h, h = 1; five-draw mean [95% CI])

| Model | Meet | Teams |
|---|---|---|
| Random forest, IP/UDP | 16.4 [8.8, 24.9] | 12.4 [8.0, 17.4] |
| Random forest, IP/UDP + RTP | 19.6 [11.2, 29.4] | 11.1 [7.0, 15.9] |
| Gradient boosting (histogram) | 13.8 [6.5, 21.7] | 10.8 [7.2, 14.8] |
| Logistic regression | 8.9 [2.8, 16.5] | 7.4 [3.6, 11.5] |
| GRU (11 s window) | 8.0 [3.9, 12.9] | 3.6 [2.0, 5.4] |
| Traffic-change rule | 0.0 [0.0, 0.0] | 6.8 [2.9, 11.0] |
| Random alarms | 1.3 [0.0, 3.2] | 1.2 [0.5, 2.1] |
| Final pipeline of Round 5 (V3) | not run | not run |

Full tables for every budget and horizon: [reference/results.csv](reference/results.csv). Checks against the paper:
[reference/acceptance.csv](reference/acceptance.csv). Random forest, traffic rule and random alarms reproduce the
paper's operating curve exactly at every budget.

## Files

| Path | Content |
|---|---|
| `TASK.md` | the fixed task: data, label, onsets, scoring, folds, budgets, endpoint |
| `qoe_bench/scoring.py` | standalone onset rule, scored-second mask, alarm policy, matching, threshold rule (numpy) |
| `qoe_bench/data.py` | readers for the files `prepare.py` writes to `benchmark/data/` |
| `evaluate.py` | the evaluation command |
| `prepare.py` | download, verification, features, labels, folds (uses `../v2`) |
| `make_reference.py` | maintainers: reference scores and acceptance checks (needs the v2 caches) |
| `tests/` | scoring rules on hand-made cases; equality with `../v2` on every call |

Tests: `python -m unittest discover -s benchmark/tests` (the equality test is skipped without the data).

## Citation

Data: Sharma et al., "Estimating WebRTC Video QoE Metrics Without Using Application Headers", IMC 2023 (vcaml);
ACM MMSys 2024 Bandwidth Estimation Challenge (emulated set). Not redistributed here.
