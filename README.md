# QoE early warning from encrypted video-call traffic

Can someone who sees only the **size and timing** of encrypted video-call packets warn **1, 3 or 5 seconds
ahead** that the received frame rate is about to drop sharply?

This repository is a careful, reproducible experiment on that question, using the public
[vcaml](https://github.com/noise-lab/vcaml) in-lab dataset (Google Meet, Microsoft Teams, Webex). It began as a
course project (CMPS 342, Advanced Computer Networks). The contribution is the **experiment design and an honest
account of what works**, not a new model: it uses logistic regression, random forests and gradient boosting.

> **Status.** Protocol **v2** is final; its results are tagged `final-results` and reproduced from a clean checkout.
> Plans: [`docs/FINAL_EXPERIMENTS_PROTOCOL.md`](docs/FINAL_EXPERIMENTS_PROTOCOL.md); results:
> [`docs/FINAL_EXPERIMENTS_RESULTS.md`](docs/FINAL_EXPERIMENTS_RESULTS.md); methods:
> [`docs/METHODS_APPENDIX.md`](docs/METHODS_APPENDIX.md). Protocol v1 is frozen ([`v1/results/`](v1/results),
> [`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md)).

## Headline results (protocol v2, h = 1, threshold for 10 false alarms per hour on validation calls)

Share of frame-rate onsets warned at least 3 s ahead on held-out calls, mean of five fold draws, 95% profile-level
bootstrap CI (`v2/results/final/paper/table_main.tex`):

| Observer | Meet (45 onsets) | Teams (132 onsets) |
|---|---|---|
| Network, IP/UDP features | 16.4% [8.8, 24.9] | 12.4% [8.0, 17.4] |
| Network, IP/UDP + RTP features | 19.6% [11.2, 29.4] | 11.1% [7.0, 15.9] |
| Random alarms | 1.3% | 1.2% |
| Receiver statistics (privileged) | 22.2% [12.5, 33.2] | 10.2% [6.1, 14.5] |

A passive observer warns far above chance, but only a minority of onsets, and a privileged receiver does little
better. The earlier v1 headline table below uses a different label and window and is kept for the record.

## Earlier headline results (protocol v1, downlink features, h = 1)

## What is measured

* **Onset:** fps <= 0.6 x baseline for at least 2 consecutive seconds (baseline = median of the previous 10
  non-degraded seconds; first 10 s ignored; baselines under 10 fps excluded).
* **Valid warning:** an alarm at second *s* counts for an onset at *t* if *h* <= *t* - *s* <= 10, with a 5 s
  cooldown and one-to-one matching of alarms to onsets.
* **Metrics:** event F1, recall, false alarms per monitored hour, share of onsets warned at least *x* seconds ahead.
* **Rules the project kept:** no tuning on test data, splits by impairment profile (so the same network condition
  never appears in both train and test), counts reported next to every number, every change logged in
  [`docs/CHANGELOG.md`](docs/CHANGELOG.md).

## Headline results (protocol v1, downlink features, h = 1)

Mean over five fold draws, with the range across draws and a 95% bootstrap CI of the mean.

| App | Best model | Event F1 | False alarms / h | Onsets (calls) |
|---|---|---|---|---|
| Meet | random forest | 0.45 (0.36-0.50) [0.35, 0.54] | 20.3 | 48 (38) |
| Teams | random forest | 0.32 (0.29-0.33) [0.27, 0.37] | 53.6 | 125 (81) |
| Webex | gradient boosting | 0.34 (0.29-0.36) [0.25, 0.43] | 17.9 | 27 (21) |

Meet shows a clear signal, Teams a weak one, and Webex rests on very few onsets. Longer horizons are harder,
and a model trained on Teams does not transfer to Meet. Read the limitations in
[`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md) and [`docs/PROJECT_RECAP.md`](docs/PROJECT_RECAP.md) before
quoting any number: the project corrected its own scoring and labels several times
(history in [`docs/TIMELINE.md`](docs/TIMELINE.md)).

## Repository layout

```
.
├── v1/                 Protocol v1: pipeline (numbered scripts 00-25), tests, report template, current results
│   ├── results/          outputs behind docs/FINAL_REPORT.md
│   ├── report_src/       template that 07_build_report.py fills in
│   ├── tests/            unit tests (25)
│   └── scratch/          smoke runs of the label-free alarm policy; not results
├── v2/                 Protocol v2: a copy of the pipeline changed for v2, plus RTP features and findings
│   ├── results/          main grid, sensitivity, transfer and final/ (final-report experiments, figures, paper table)
│   ├── scratch/          dry runs and diagnostic grids; not results
│   └── tests/            unit tests (92)
├── archive/            Frozen result snapshots of earlier stages (see docs/TIMELINE.md)
├── docs/               Report, story, recap, timeline, changelog, audit findings
├── requirements.txt
└── manifest.csv        (not in git) list of calls and where their files are on your disk
```

`v1/` and `v2/` each hold a complete, self-contained pipeline (`qoe_common.py` and `cv_helpers.py` differ between
them). They are run from inside their own folder. v1 is not edited any more.

## Where to start reading

| If you want | Read |
|---|---|
| The story in plain English | [`docs/PROJECT_STORY_SIMPLE.md`](docs/PROJECT_STORY_SIMPLE.md) |
| The full results and limits | [`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md) |
| A short account of what was done and found | [`docs/PROJECT_RECAP.md`](docs/PROJECT_RECAP.md) |
| Which result version is which, and why each was replaced | [`docs/TIMELINE.md`](docs/TIMELINE.md) |
| Every change to a definition, parser, split or metric | [`docs/CHANGELOG.md`](docs/CHANGELOG.md) |
| What was audited and what was found | [`docs/AUDIT_FINDINGS.md`](docs/AUDIT_FINDINGS.md), [`docs/AUDIT_FINDINGS_2.md`](docs/AUDIT_FINDINGS_2.md) |
| What protocol v2 changes | [`v2/README.md`](v2/README.md), [`v2/FEATURE_DICTIONARY.md`](v2/FEATURE_DICTIONARY.md) |

## Setup

```bash
python3.13 -m venv .venv && source .venv/bin/activate      # Windows: py -3.13 -m venv .venv; .venv\Scripts\activate
pip install -r requirements.txt
```

The versions are pinned on purpose: with pandas 3 one Webex call fails to build and the call set changes.

### Reproduce the final (v2) results

```bash
cd v2
pip install gdown                                   # only for the download
python download_data.py --dest <data dir outside the repo>       # downloads, verifies SHA-256, extracts, builds ../manifest.csv
QOE_CACHE=<cache dir> PY=python VCAML_DATA=<data dir> bash reproduce_final.sh   # about 7-8 h on 8 cores
python -m unittest discover -s tests                # 92 tests
```

`reproduce_final.sh` regenerates every table and figure from the raw release, with fixed seeds. One step (R2)
reads a public sample of the MMSys 2024 challenge data over the internet. The outputs are listed in
`v2/results/final/README.md`. A clean-checkout run reproduces the committed files bit for bit
(`docs/FINAL_EXPERIMENTS_RESULTS.md`, R6). No result file records local paths: `qoe_common.provenance` writes home
directories as `~`, and `python scrub_paths.py --check` verifies this.

### Data

The data are **not** in this repository. vcaml states no licence, so they are not redistributed;
`v2/download_data.py` fetches the in-lab archive (200 MB) from the authors' link and checks it against the
SHA-256 of the archive used here. By hand: `make download-data` in <https://github.com/noise-lab/vcaml>, extract it
outside the repo, then build the manifest that pairs each packet CSV with its WebRTC stats JSON:

```bash
python v1/00_make_manifest.py --data-root <folder containing in_lab_data and real_world_data> --out manifest.csv
```

Open `manifest.csv` and check it. It stores absolute paths, so it stays out of git. Feature caches are large;
point `--cache` at a directory outside the repo.

### Run

Every script is run from inside `v1/` or `v2/`, so the manifest is `../manifest.csv`:

```bash
cd v1
python 16_build_caches.py --manifest ../manifest.csv --cache <cache-dir>
python 05_cv_eval.py --manifest ../manifest.csv --app meet --dataset in_lab --variant down --label-shift 1 \
       --repeats 2 --boot 1000 --out results/ --cache <cache-dir>
```

The complete, ordered recipe (direction check, caches, five fold draws, secondary analyses, report) is section 12
of [`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md). It was written when the manifest sat next to the scripts, so
replace `manifest.csv` with `../manifest.csv`. Script-level notes and the defaults the authors chose are in
[`v1/README.md`](v1/README.md).

### Tests

```bash
cd v1 && python -m unittest discover -s tests      # 25 tests
cd v2 && python -m unittest discover -s tests      # 92 tests
```

Most tests use synthetic traces and need no data. A few check real calls (for example that dropping RTP columns
changes nothing); they are **skipped** unless `manifest.csv` exists and points at files on your machine (or set
`QOE_MANIFEST`).

### Rebuild the report without any data

`v1/07_build_report.py` builds `docs/FINAL_REPORT.md` from the result files committed in `v1/results/` and
`archive/`, so it runs without the dataset:

```bash
cd v1 && python 07_build_report.py
```

Expect a few last-digit differences in some rounded table cells across numpy/pandas versions.

## Notes on provenance

Each result file has a `*_meta.json` recording the library versions, constants and command line used.
`v2/results/data_checksums.csv` holds SHA-256 checksums of the released data files, and
`archive/results_frozen_counter_dt_primary/SHA256SUMS` covers one frozen snapshot (except `code/manifest.csv`,
which is not published because it holds local paths).
