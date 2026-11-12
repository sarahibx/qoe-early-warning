# Progress report — early-warning pipeline, first contact with real data

Status: **Steps 0–3 complete** (setup, manifest, audit, threshold sweep). Paused here per
instruction before running baselines (step 4), precursor plots (step 5), or rebuilding the
report (step 6).

## 1. Data location (deliberately kept out of the project folder)

- `project_code/` is inside a OneDrive-synced folder. Extracting the ~850MB of zips there was
  extremely slow — even plain `ls`/`find` calls were timing out mid-extraction — and would have
  queued a large cloud upload.
- Raw data now lives at:
  - `C:\Users\SarahIbrahim\Downloads\vcaml_data\in_lab_data\` (1786 files, matches zip exactly)
  - `C:\Users\SarahIbrahim\Downloads\vcaml_data\real_world_data\` (7443 files, matches zip exactly)
- Per-call feature cache lives at `C:\Users\SarahIbrahim\Downloads\vcaml_cache\` (also kept out
  of OneDrive — the first `01_audit.py` attempt with the default `cache/` inside the project
  folder hung for 5+ minutes writing zero files before I killed it and moved the cache out).
- **Every pipeline script invocation for this project must pass:**
  `--cache "C:\Users\SarahIbrahim\Downloads\vcaml_cache"`

## 2. Manifest (Step 1)

```
python 00_make_manifest.py --data-root "C:\Users\SarahIbrahim\Downloads\vcaml_data" --out manifest.csv
```

- **4554 calls paired**, 118 packet CSVs left unpaired.
- Checked the unpaired list by hand: every one of the 118 genuinely has no `.json` label file
  sitting next to it (confirmed by directory listing) — a real gap in the released data, not a
  pairing bug.
- No `unknown` values in `dataset` or `app`.
- Per (dataset, app) call counts: in_lab meet 300, teams 293, webex 300; real_world meet 550,
  teams 604, webex 2507.

**Code change — `00_make_manifest.py`:** `net_csv`/`label_path` are now written as **absolute**
paths (`n.resolve()`), not paths relative to the data-root's parent. Reason: the data root now
lives outside the repo (Downloads, not `project_code/data/`), and the old relative scheme only
worked if `manifest.csv` sat next to the data. `qoe_common.read_manifest` already handled
absolute paths correctly — only the manifest *writer* assumed co-location.

## 3. Audit (Step 2) — two real adapter bugs found and fixed

```
python 01_audit.py --manifest manifest.csv --out results/ --cache "C:\Users\SarahIbrahim\Downloads\vcaml_cache"
```

### Bug 1 — WebRTC JSON label parser never matched anything (100% failure on first run)

`_labels_from_webrtc_json` in `qoe_common.py` looked for the substring `"inbound"` inside the
stat **key name** itself. Real `chrome://webrtc-internals` dumps don't name keys that way — each
stat series is keyed by an opaque per-track code (e.g. `IT01V2416075018-framesPerSecond`), and
`"inbound-rtp"` only appears in that series' own `statsType` field, never in the key string. So
the matcher found zero candidates on **every one of the 4554 real calls** and raised "no inbound
frame-rate stat found" every time.

Fixed by checking `s["statsType"] == "inbound-rtp"` instead of scanning the key text. Verified
this gives exactly one unambiguous match per call across meet/teams/webex, both in-lab and
real-world samples. Also fixed the timestamp construction: a stat's `values` are spaced only
*approximately* 1 second apart (e.g. 48 samples spanning 46.5s), so timestamps are now
interpolated between that series' own `startTime`/`endTime` (`np.linspace`) instead of assumed
to be an exact 1 Hz grid from `startTime`.

### Bug 2 — `best_lag` crashed on short calls (15 calls)

The lag-window slicing `a[max(L,0): len(a)+min(L,0)]` relies on Python's negative-index slicing
semantics, which silently builds mismatched-length arrays once a call's labeled duration is
`<= max_lag` (5s) — e.g. a 4-second call produced a length-0 array for one side and length-3 for
the other at lag=±5, crashing `np.isnan(x) | np.isnan(y)` with a broadcast error. Fixed by
clamping both arrays to a common length up front and skipping any `|lag| >= call length`.

### Audit table (post-fix)

| dataset | app | listed | loaded | hours | pct_zero_fps | RTP_ok% | lag≠0% | events | calls w/ event | enough for CI (≥20) |
|---|---|---|---|---|---|---|---|---|---|---|
| in_lab | meet | 300 | 299 | 3.05 | 0.0% | 0.0% | 91.6% | 60 | 46 | **Yes** |
| in_lab | teams | 293 | 291 | 4.12 | 0.0% | 23.0% | 80.8% | 69 | 52 | **Yes** |
| in_lab | webex | 300 | 300 | 3.83 | 6.6% | 0.0% | 62.7% | 2 | 2 | No |
| real_world | meet | 550 | 540 | 2.52 | 6.5% | 0.0% | 0.4% | 1 | 1 | No |
| real_world | teams | 604 | 399 | 2.09 | 9.5% | 0.0% | 34.3% | 0 | 0 | No |
| real_world | webex | 2507 | 1987 | 9.58 | 1.3% | 0.0% | 4.6% | 3 | 3 | No |

### Load failures: 738 total (down from 753 pre-fix; the fix recovered 14 calls, one of the
original 15 broadcast-error calls also lacked a video stat)

- 737: "no inbound video frame-rate stat found" — the JSON genuinely has no inbound-rtp video
  track (audio-only sessions, screen-share-only, or truncated captures). This is a real property
  of the data, confirmed by inspecting several of the files by hand, not a bug.
- 1: `JSONDecodeError` — one empty/corrupt label file.
- Failures are overwhelmingly real-world (it has far more listed-vs-loaded gap: webex
  2507→1987, teams 604→399, meet 550→540) vs in-lab (meet 300→299, teams 293→291, webex 300→300).

### Headline finding: real-world "calls" are too short for the event definition to fire

Checked call durations directly (`seconds` column in `audit_per_call.csv`):

| dataset | app | median s | % calls ≥20s | % calls ≥30s |
|---|---|---|---|---|
| in_lab | meet | 38 | 99.3% | 93.3% |
| in_lab | teams | 53 | 98.6% | 94.5% |
| in_lab | webex | 48 | 98.7% | 90.7% |
| real_world | meet | 18 | 1.5% | **0.0%** |
| real_world | teams | 20 | 50.1% | **0.0%** |
| real_world | webex | 18 | 15.2% | **0.0%** |

**Not one real-world call across any app reaches 30 seconds.** The event detector needs the
first 10s ignored plus a 10-second baseline before it can even look for a drop — for a ~18-20s
capture that leaves almost no room to register an onset. This is why real-world events are
near-zero (0–3 per app, vs. 60–69 for in-lab meet/teams): the real-world files are short,
periodic webrtc-internals snapshots (one ~20s capture roughly every 1.5–2 hours per client, per
the folder listing), not continuous full-call recordings. This is a data-granularity mismatch,
not evidence that real-world calls are more stable — and I did not shrink the baseline/startup
window to compensate, since that's a defined parameter you asked not to change without
discussion.

### Lag/alignment nuance

`lag_ne0_pct` is high for in-lab (63–92%), which the audit's own eyeball-check guidance flags as
"possible clock misalignment." Looked closer: `align_assumed_pct` is 0% everywhere (every call
has verified absolute timestamps on both the packet and label side — alignment is *not* a
heuristic guess), and the per-call lag distribution is scattered across the full ±5s search
window with no dominant constant offset (e.g. in-lab meet: -5s×11, -4s×14, -3s×23, -2s×82,
-1s×73, 0s×23, +1s×7 … +5s×21), alongside fairly weak correlation at lag 0 (`corr_lag0` mean
0.2–0.5). That pattern reads as **noisy byte-rate-vs-fps correlation** (byte rate is an imperfect
proxy for frame rate at 1-second granularity), not a fixable systematic clock shift. For
real-world, the lag check itself is unreliable: only 6/540 (meet), 169/399 (teams), 296/1987
(webex) calls had enough overlapping points (≥20) to compute a lag at all — a direct consequence
of the short-call problem above, not a separate alignment issue.

### RTP availability

`rtp_ok_pct` is 0% for meet and webex in both datasets, and only ~23% for in-lab teams. The
"IP/UDP + RTP metadata" comparison (the project's core second axis) is therefore only
meaningful for **in-lab Teams**, and even there for under a quarter of its calls.

## 4. Threshold sweep (Step 3)

```
python 02_threshold_sweep.py --manifest manifest.csv --out results/ --cache "C:\Users\SarahIbrahim\Downloads\vcaml_cache"
```

Note: this script groups by `app` only, not `(dataset, app)`, so each row below **pools in-lab
and real-world calls together** (e.g. "meet" = 299 in-lab + 540 real-world = 839 calls). Given
real-world's near-zero event contribution (above), these numbers are effectively dominated by
the in-lab calls, diluted by a large near-zero-signal real-world tail.

| variant | meet events/hr | teams events/hr | webex events/hr |
|---|---|---|---|
| drop≥30%, 2s | 13.8 | 17.2 | 0.45 |
| drop≥30%, 3s | 10.8 | 12.6 | 0.15 |
| drop≥40%, 2s (primary) | 11.0 | 11.1 | 0.37 |
| drop≥40%, 3s | 7.4 | 6.8 | 0.07 |
| drop≥50%, 2s | 7.5 | 7.1 | 0.30 |
| drop≥50%, 3s | 4.5 | 4.7 | 0.07 |
| fixed <15fps, 2s | 16.5 | 18.8 | 0.30 |
| fixed <15fps, 3s | 12.7 | 10.3 | 0.22 |

Meet and teams produce a usable number of events under every threshold/persistence combination
tried; webex stays under 1 event/hour regardless of threshold — this isn't an artifact of the
specific 40%/2s definition, it holds across the whole sweep. Full table: `results/threshold_sweep.csv`.

## 5. Code changes summary (all three, with why)

| File | Change | Why |
|---|---|---|
| `00_make_manifest.py` | `net_csv`/`label_path` written as absolute paths instead of paths relative to data-root's parent | data now lives outside the repo; old scheme assumed manifest.csv and data-root shared a parent folder |
| `qoe_common.py::_labels_from_webrtc_json` | Match stats by `statsType == "inbound-rtp"` instead of the substring `"inbound"` in the key name; interpolate timestamps between each series' own start/end instead of assuming exact 1Hz | the key-substring match found nothing on all 4554 real calls — confirmed root cause by inspecting real JSON structure directly |
| `qoe_common.py::best_lag` | Clamp both arrays to a common length and skip any `\|lag\| >= call length` before slicing | Python's negative-slice semantics silently built mismatched-length arrays for calls shorter than the 5s max-lag window, crashing 15 real calls |

## 6. Decision made with you mid-run

Given the real-world call-duration finding, you chose: **scope the main research question to
in-lab meet & teams** (the only two app/dataset combos with enough events for bootstrap CIs —
46 and 52 calls-with-event respectively). Webex and real-world will still get sweep-level counts
(done, above) for completeness, reported as insufficient-data/negative results rather than full
baseline comparisons.

## 7. What's NOT done yet (waiting for the go-ahead)

- Step 4 — baselines (majority/random/traffic-threshold/logistic regression at 1/3/5s, plus
  `--features rtp` and `--rf` variants) for in-lab meet and teams.
- Step 5 — precursor plots for in-lab meet and teams (webex/real-world apps don't have the ≥5
  event windows the script requires, so those will be skipped or will self-report as
  insufficient).
- Step 6 — copying `results/` next to `report/main.tex`, rebuilding the PDF, and rewriting the
  "Progress so far" section to describe what was actually run on real data (currently says
  synthetic-only).

## 8. Anomalies / things worth double-checking later

- Real-world data is structurally short snapshots, not full calls — worth stating explicitly in
  the report's limitations, since it affects how the real-world results should be read.
- In-lab webex: only 2 events across 300 calls (vs. 60–69 for meet/teams) — even restricted to
  in-lab, webex looks like a qualitatively different (more stable, or differently instrumented)
  app and probably shouldn't be folded into a pooled "in-lab" claim without a caveat.
- RTP metadata is close to unavailable for this release of the data (0% for meet/webex, 23% for
  in-lab teams) — the RTP-vs-no-RTP comparison promised in the project description will likely
  only be reportable for in-lab Teams, with a small sample caveat.
