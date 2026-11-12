# Frozen results: real-spacing counter labels, primary CV only (stage 4)

Snapshot taken 2026-10-16 19:0x, right after the primary CV finished and before any downstream rerun.

- Labels `counter_dt`: fps = frames decoded since the previous stats sample / that sample's real spacing
  (from counter/rate pairs), placed on the 1 Hz grid by real time; seconds without a sample are NaN.
- Features: downlink only (`--variant down`), client = hashed address with the peer-count tie-break.
- Calibrated label shift +1 s for every app (`calibration.json`).
- CV: grouped 5-fold over impairment profiles, 2 repeats, 1000 call-level bootstraps (seed 12345).
- Caches: `Downloads\vcaml_cache_down` (and `_up`, `_both`, not yet used in CV at this stage).

Contents
- `cv_in_lab_{meet,teams,webex}_shift1_*`: the primary CV (headline, fa_matched, leadcdf, pairwise, stability, meta).
- `calibration.json`, `label_offset_calibration.csv`, `direction_check*.csv`: recalibration on these labels.
- `onset_audit_corrected.csv`, `onset_gallery_*`: re-audit and the 20-onsets-per-app gallery.
- `onset_sanity*.csv`: the check on the superseded mean-spacing labels that triggered this stage.
- `logs/`: run logs. `code/`: exact copy of every script, test, report template, manifest and CHANGELOG used.
- `SHA256SUMS`: checksums of every file here.

h = 1, valF1 threshold, F1 [95% CI] at FA/h: Meet RF 0.50 [0.39, 0.60] @ 19; Teams RF 0.33 [0.27, 0.39] @ 48;
Webex RF 0.30 [0.21, 0.39] @ 28 / LR 0.30 [0.20, 0.41] @ 21. Onsets 48 / 125 / 27.

Reproduce: `python 05_cv_eval.py --manifest manifest.csv --app <app> --dataset in_lab --variant down
--label-shift 1 --repeats 2 --boot 1000 --out results/ --cache <Downloads\vcaml_cache>` with the code in `code/`.
See `../TIMELINE.md` for how this stage relates to the earlier ones.
