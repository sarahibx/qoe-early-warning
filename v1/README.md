# Protocol v1 pipeline

The pipeline behind every number in [`results/`](results) and in [`../docs/FINAL_REPORT.md`](../docs/FINAL_REPORT.md),
including the label-free alarm-policy fix of 2026-10-19. **It is frozen**: protocol v2 lives in [`../v2/`](../v2).
Run everything from this folder; the manifest is shared at the repository root (`--manifest ../manifest.csv`).

Setup, data download and the manifest are explained in the [top-level README](../README.md).

## Scripts

Shared code: `qoe_common.py` (loading, features, labels, events, alarms, scoring) and `cv_helpers.py` (fold and
bootstrap helpers). Scripts import them by name, so run from this folder.

| Script | What it does |
|---|---|
| `00_make_manifest.py` | pair each packet CSV with its WebRTC stats JSON -> `manifest.csv` (check it by hand) |
| `01_audit.py`, `02_threshold_sweep.py` | data audit; sensitivity of the onset definition |
| `03_baselines.py`, `04_precursors.py` | first baselines on random splits, precursor plots (**superseded**; `03` is kept only so stage-0 numbers reproduce) |
| `05_cv_eval.py` | **main evaluation**: grouped 5-fold CV, bootstrap CIs, false-alarm-matched comparison, lead-time curves |
| `06_make_tables.py`, `07_build_report.py` | generate markdown tables and `../docs/FINAL_REPORT.md` from result files (no hand-typed numbers) |
| `08_lag_table.py`, `15_direction_check.py` | label/packet alignment and client-direction checks |
| `09`-`11`, `13`, `14` | feature importance, estimator baseline, cross-app transfer, alternative labels, traffic rule |
| `12_decode_profiles.py` | decode impairment profiles from call folder names |
| `16_build_caches.py` | build per-call feature caches (down / up / both) |
| `17`-`19` | onset audit, sanity check and gallery |
| `20_lead_impairment.py` | lead time versus random alarms, split by impairment type |
| `21_multi_draw.py`, `22_combine_draws.py` | five fold draws and their combined headline / secondary tables |
| `23`-`25` | RTP coverage, collection-date confound, processing-time measurements |
| `make_synthetic.py` | synthetic calls for smoke tests (numbers from it mean nothing) |
| `run_direction_rerun.sh` | the direction/shift sensitivity runs of 2026-10-16 |

The ordered run recipe is section 12 of the final report. `report_src/FINAL_REPORT.template.md` is the template
`07_build_report.py` fills in.

## Smoke test on synthetic data

```bash
python make_synthetic.py --out ../synth --calls 20            # add --signal 0 to remove the planted precursor
python 02_threshold_sweep.py --manifest ../synth/manifest.csv --out ../synth_out --cache ../synth_cache
```

With a planted precursor the models find it; with `--signal 0` logistic regression performs like the random
baseline. The synthetic folder layout has no impairment-profile ids, so `05_cv_eval.py` (which folds by profile)
cannot be run on it. Never paste a number from synthetic data into a report.

## Parameters that are the authors' defaults, not from the literature

Event baseline = median of the last 10 non-degraded seconds; startup 10 s; minimum baseline 10 fps; alarm cooldown
5 s; maximum useful lead 10 s; burst gap 5 ms. They are defined in `qoe_common.py`, were decided on training and
validation calls only, and every change to them is logged in [`../docs/CHANGELOG.md`](../docs/CHANGELOG.md).

## Tests

`python -m unittest discover -s tests` (25 tests). Two need the real data and are skipped without it.
