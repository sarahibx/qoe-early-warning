# Task 6: label settled, RTP rules finished, caches rebuilt (2026-10-21)

> Updated by task 7 ([FINDINGS_TASK7.md](FINDINGS_TASK7.md)): the near-3000 Webex jumps are now discontinuities under the rate-based jump rule (Webex losses 203,880 -> 1,080), and rows without a video stream are 0 with `rtp_no_video` = 1.

No model was trained on RTP features, and no five-draw rerun was done. All 80 tests pass (`python -m unittest discover -s tests`, from `v2/`).

## 1. Label vs stream: not track switches, so the label stays

`28_label_track_check.py` checked the calls where RTP frames completed are at least 1.5× the received label. After the rebuild there are 24 such calls (Teams 13, Webex 10, Meet 1); before it there were 25.

- In 24 of 24, the label track's SSRC (from the WebRTC stats) is the video SSRC seen in the packets.
- The other inbound video tracks (6 per Teams/Webex call) never receive a single frame. So no other track's `framesReceived` rises within ±2 s of a label drop: **0 track switches.**
- The mismatch is on one stream. Frames arrive complete (marker = distinct timestamps) but are missing from that track's `framesReceived`.
- So the label, the onset counts, the +1 s calibration and the Webex count (14 calls with an onset, descriptive) are unchanged.
- The **16 onsets** in these calls (Teams 11, Webex 5) are marked "label and network disagree" in `results/onsets_label_network_disagree.csv`, for the error analysis.

## 2. RFC 3550 restart rule

- **Rule:** a forward step above 3000 or a backward step above 100 on one SSRC is a restart. It resets that SSRC's sequence state, counts no loss, and drops gaps still pending.
- **New feature:** `rtp_restarts` (per second, with its transforms) is in the dictionary, which now has 101 rows.
- **Tests:**
  - a jump of 3001 is a restart and no loss;
  - a jump of 2999 counts 2998 losses;
  - a backward jump of 101 is a restart, while one of 100 counts as out of order;
  - the state resets.
- **Webex losses: 224,663 before, 203,880 after** (67 restarts in 21 calls).
- **The artefact mostly remains.** 86 Webex calls each have one jump of **1001–3000** numbers. These are below the RFC threshold, so they still count as loss: 195,215 numbers, about 96% of Webex's losses.

**Decision for you:** should the loss feature handle these near-3000 jumps differently? I did not change the threshold.

## 3. Video stream chosen from packets seen so far

At each row, the valid SSRCs and the video payload type come from packets up to the end of that row, using the same rules (at least 50 packets, at least 90% of steps exactly +1, largest mean size).

**Agreement with the whole-call choice**, as a share of rows after startup:

| | Meet | Teams | Webex |
|---|---|---|---|
| Same video stream | 96.3% | 99.8% | 93.4% |
| Same valid-SSRC set too | 82.8% | 90.3% | 80.9% |

- **Rows with no video stream:** 143 Webex rows have none yet; Meet and Teams have none.
- **Calls with full agreement:** 274 Meet, 287 Teams and 261 Webex calls match on every row.
- **What still uses the whole call:**
  - eligibility, which is a study-inclusion rule, as you specified;
  - the client address, stated as an assumption.
- **Causality test:** it now re-derives the stream choice from the truncated packets (synthetic call and one real call), and rows up to s are unchanged.
- **Effect on the bug check:** frames completed vs the label correlate at 0.96 / 0.90 / 0.90 (pooled, +1 s). Webex was 0.93 with the whole-call choice.

**A second bug, found and fixed while checking the restart rule:** my rewrite tracked sequence numbers per (SSRC, payload type). Meet sends payload types 99 and 46 on one SSRC in one sequence space, so the split invented gaps; Meet's losses rose to 3,280. Sequence state is now per SSRC across all payload types, and Meet's losses are back to 1,862. A regression test is added.

## 4. IP/UDP cache rebuilt with the stable sort

- **Rebuilt:** both downlink caches, received label (`_down_recv`) and decoded label (`_down`). The old ones are kept as `*_presort`.
- **Comparison:** 789 of 889 calls are identical. The other 100 differ only in `len_std`, by at most 2.3e-13. Labels and onsets are identical.
- **Scratch grid:** all 18 runs reproduce **exactly**: 90 of 90 output CSVs are bit-identical, including headline, delivered, pairwise, random-control seeds and fa_matched.
- **v1:** v1 reads `vcaml_cache_down`, so it now gets these rebuilt files; they differ only at that rounding level.

## Outputs

- **Label check:** `results/label_track_check.csv`, `onsets_label_network_disagree.csv`.
- **RTP checks:** `results/rtp/`. This includes `rtp_selection_agreement.csv`, `rtp_checks.json` (losses after) and `rtp_checks_before_restart_rule.json` (losses before).
- **Cache and grid checks:** `scratch/cache_rebuild_check.json`, `scratch/grid_rebuilt/reproduction.json`, `scratch/near_threshold_jumps.csv`.
- **Dictionary:** `FEATURE_DICTIONARY.md`.
