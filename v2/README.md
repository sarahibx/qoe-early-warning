# Protocol v2 code

The scripts in [`../v1/`](../v1) are **v1**: the protocol behind every number in `../v1/results/` and the report ([`../docs/FINAL_REPORT.md`](../docs/FINAL_REPORT.md)),
plus the label-free alarm-policy fix of 2026-10-19. This folder is a copy of that pipeline, changed for
protocol v2. v1 is not edited further. Run everything from this folder; the manifest is shared
(`--manifest ../manifest.csv`).

| Change | Where | Other behaviour kept behind |
|---|---|---|
| E11 label: fps = delta framesReceived / real sample spacing on the same video track, same grid and missing-sample rules as the decoded label | `qoe_common.counter_fps_real_dt(counter=...)`, label mode `received_dt`, `label_track` | `--label decoded` (v1 label) |
| Horizon rule, **corrected window** (default): an alarm on row s is credited at horizon h if the onset second satisfies s + h + 1 <= t <= s + wmax + 1 (`--wmax`, default 10); training targets use the same rule; one-to-one matching (earliest unused alarm per onset) and the 5 s cooldown kept | `qoe_common.window_rows`, `make_targets`, `score_call` | `--window exact` (only t = s + h + 1; the first v2 rule, E12), `--window v1` (s + h <= t <= s + 10) |
| Delivered warning per credited alarm = t - s - 1 - 0.083 s; `warned_dw3` / `warned_dw5` = onsets warned with delivered warning >= 3 / 5 s | `qoe_common.score_call`; `05_cv_eval.delivered_rows` -> `cv_<tag>_delivered.csv`; `20` -> `delivered_shares_<app>.csv`; `21` kind `dw` | -- |
| E8 primary random control `vr_<model>`: random scores fired at the model's alarm count on the validation fold (same calls, same cooldown), averaged over 100 seeds; the test-count control `rm_<model>` is kept as the second control | `05_cv_eval.vr_control` (also used by `20`), `cv_<tag>_vr_seeds.csv` | -- |
| E5 group-level bootstrap over impairment-profile groups, the same groups for every method | `05_cv_eval.boot_weights` / `boot(groups=...)`, `cv_helpers` | identical to the call bootstrap when every group holds one call (all three apps) |
| RTP setting `--setting rtp`: every IP/UDP feature unchanged plus 12 RTP features (frames completed, frame size, frame spacing in media and arrival time, sequence loss / reordering / duplicates, other payload types, RFC 3550 jitter) and their 3 s / 5 s context transforms, on the same packets and calls; video stream chosen per row from the packets seen so far; RFC 3550 restart rule plus the rate-based jump rule (a forward jump > 100 above 2 x the stream's packet rate x the arrival gap; both in `rtp_restarts`); `rtp_no_video` flag with every RTP feature 0 before a video stream exists; per-call eligibility (>= 90% of downlink bytes after startup valid RTP, a video SSRC). **No model may use it yet:** `protocol_from_args` refuses `--setting rtp` in every model script | `rtp_features.py`, `qoe_common.build_calls(setting=)`, cache `<cache>_down_recv_rtp`; checks in `27_rtp_feature_check.py` -> `results/rtp/` | `--setting ipudp` (default) |
| Feature dictionary (E10): one row per feature column, IP/UDP and RTP | `feature_dictionary.py` -> `FEATURE_DICTIONARY.md` (coverage tested) | -- |
| Descriptive cells: an app-and-setting cell with fewer than 20 calls containing an onset shows counts and point estimates only (no CI, no ranking); 05 writes `calls_with_onset` / `descriptive` to its meta | `qoe_common.is_descriptive`, `06_make_tables.py`, `07_build_report.py` (central `md()`) | -- |

Caches: the received-frame label has its own feature caches (`<cache>_down_recv`); `--label decoded` reuses the
v1 caches (`<cache>_down`). Scripts new in v2: `26_label_v2_check.py` (calibration of the new label and agreement
with the decoded label). `07_build_report.py` reads the v1 template (`../v1/report_src/`) and writes
`FINAL_REPORT_v2.md`; the v2 prose is not written yet. Tests: `python -m unittest discover -s tests`.
Protocol checklist (code facts per [confirm] item): `PROTOCOL_V2_CHECKLIST.md`. Draw-0 dry run of the rerun: `sh scratch/dryrun/run_dryrun.sh`.
Outputs go to `results/` (facts) and `scratch/` (smoke runs and the diagnostic grid, not results) in this folder.
