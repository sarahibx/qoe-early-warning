# Task 7: last RTP rules, protocol checklist, dry run (2026-10-21)

No model was trained on RTP features, and no five-draw rerun was done. All 85 tests pass (from `v2/`).

## 1. Jump rule

**The rule:** a forward step d > 100 that is not an RFC restart is a discontinuity when d > 2 × r × g. It counts no loss and is counted in `rtp_restarts`. The 3000 / 100 RFC rule is unchanged and is checked first.
- g = the arrival gap at the jump.
- r = the stream's packets per second over the 5 s **before** the gap. A window ending at the jump would contain the gap and read 0 after any outage of 5 s or more. On the jumps checked, both readings agree.

**Tests:** all pass.
- 2,000 numbers after 0.05 s at 100 pkt/s: a discontinuity.
- 20 numbers after 0.5 s: 19 losses.
- 500 numbers in a 3 s gap: still loss.

**The 86 Webex jumps:** all 86 are discontinuities, so they are renumberings, not outages.
- Arrival gap: 0.009–0.18 s (median 0.05).
- The stream could have sent 0.1–4.3 packets in it (median 0.9), but skipped 1,025–2,961 numbers.
- All are 28–55 s into the call, on the chosen video stream.
- Per jump: `scratch/jump_rule_jumps.csv`.

**Counted losses, eligible calls:**

| | Meet | Teams | Webex |
|---|---|---|---|
| Task 6 | 1,862 | 12,021 | 203,880 |
| **Now** | **986** | **7,440** | **1,080** |
| Restarts and discontinuities | 2 | 26 | 214 |

On Meet and Teams the rule fires on 27 jumps of 101–801 numbers. They come after gaps of 0.01–0.6 s, in which the stream could have sent at most 6.6 packets.

**⚑ For you: ping-pong pairs.** 285 Webex discontinuities (14 calls) come in pairs:
- a re-sent old number more than 100 below the highest triggers the RFC backward restart;
- the next normal packet then triggers the rate rule.

Before this rule, the jump back up counted as about 117 losses of packets that had already arrived. Now it is 2 restarts, and the re-sent packets are not counted as duplicates. RFC 3550's probation step (restart only if the next packet confirms the jump) would avoid this. You said to keep 3000 / 100 as is, so I did not add it. Details: `scratch/pingpong_check.csv`.

## 2. `rtp_no_video`

- Rows with no video stream yet now have every RTP feature 0 and `rtp_no_video` = 1 (no transforms).
- After startup there are 143 such Webex rows, and none on Meet or Teams.
- A test is added. The dictionary has 102 rows.

## 3. Protocol checklist: ⚑ the Protocol v2 document was not found

I searched the project, `qoe_project/`, Downloads and all earlier task messages and found no Protocol v2 document with [confirm] boxes. So I could not edit its wording.

`PROTOCOL_V2_CHECKLIST.md` instead states, for each of the 9 items, what the code does, with the file and function, and ticks each item. No code was changed for it.

**Behaviour a protocol text could easily get wrong (⚑):**
- **Data checksums:** the pipeline computes none. They are now recorded for all 9,108 data files and the zips, in `results/data_checksums*.csv`.
- **Code version:** the meta files cannot identify it (`no-commit`).
- **Baseline lookback:** it has no time limit; it uses the last 10 unflagged labelled seconds, however far back.
- **Recovery mask:** an episode's extension stops at the first missing label second.

**Next step:** send me the document and I'll mark each box against it.

## 4. Dry run: draw 0, IP/UDP, all apps, h = 1 / 3 / 5, every model and control

**What ran:** `scratch/dryrun/run_dryrun.sh`.
- 05, 20, 21 and 10 for each app;
- 21 combine, 11, 09, 22, 06.

07 was skipped because the v2 prose is not written yet.

**Result:**
- All 17 steps exit with code 0, in **1 h 54 min**.
- **It reproduces the scratch grid's received + corrected cell exactly:** 39 of 39 CSVs, every grid row present, every number identical (`scratch/dryrun/reproduction.json`).
- The other models change no random-forest or control number.

**Time per step (s):**

| | Meet | Teams | Webex |
|---|---|---|---|
| 05 | 209 | 224 | 302 |
| 20 | 463 | 321 | 441 |
| 21 | 701 | 543 | 767 |
| 10 | 209 | 85 | 56 |

11 took 1,713 s, 09 took 738 s, and the combine and table steps 46 s.

**Five-draw time on this laptop, one step at a time** (i7-12650H, 16 threads):

| Run | Time |
|---|---|
| IP/UDP: 5 × the per-draw steps (20, 21, 10, 11; 88 min each), plus 05, 09 and tables once | **≈ 7.8 h** (8.6 h if 05 runs all five draws) |
| RTP setting, the same scripts | **≈ 12–20 h** |
| **Both settings** | **≈ 20–28 h** |
| RTP for the headline only (05, 20, 21) | ≈ 7–12 h instead of 12–20 h |

**How the RTP estimate was made** (`scratch/rtp_width_timing.json`; no RTP features used): the same models were fitted on IP/UDP data padded with random-noise columns to the RTP matrix's width, 98 columns.
- The fits took 1.9× (random forest), 2.7× (gradient boosting) and 2.6× (all three) as long as at 32 columns.
- Scoring, the random controls and the bootstrap do not grow with the number of columns, so the whole RTP run should take 1.5–2.6× the IP/UDP time.

Running the apps side by side would shorten the run, but I haven't measured by how much.
