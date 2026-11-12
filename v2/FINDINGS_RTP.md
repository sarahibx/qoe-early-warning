# RTP setting: features and checks only (2026-10-21)

> Updated by task 6, see [FINDINGS_TASK6.md](FINDINGS_TASK6.md):
> - **Label:** the label/stream mismatches are not track switches, so the label stays.
> - **Loss:** the RFC 3550 restart rule is added (`rtp_restarts`).
> - **Stream choice:** now causal; the per-call choice below is superseded.
> - **Caches:** rebuilt; the grid reproduces exactly.

**Ground rule kept.** No model was trained or evaluated on RTP features. Every model script stops on `--setting rtp` (`qoe_common.protocol_from_args`; this is tested).

## What was built

`--setting rtp` builds every IP/UDP feature unchanged, plus 12 RTP features (`rtp_features.py`) and their 3 s and 5 s transforms (m3, m5, std5, slope5):
- **Same selection as IP/UDP:** the packets (downlink, identified client) and the calls are the same.
- **Valid SSRCs:** the task-2 rule.
- **Video payload type:** the payload type with the largest mean packet size, per call.

**Not yet decided — stream choice is per call.** Valid SSRCs, the video payload type and eligibility are decided from the whole call. Within a call, every row uses only packets that arrived by the end of that row. The causality test holds with the stream selection fixed. A causal selection rule (for example, from the 10 s startup) would be your call.

## Bug found by the sanity check, fixed and logged

The packet CSVs are not in time order (one Webex file has 313 time decreases). `load_packets` sorted them with pandas' default **unstable** sort, which scrambled packets that share a capture time. Effects before the fix:
- On some calls the video SSRC failed the +1 sequence-step rule.
- Webex sometimes took audio (payload type 111) as video.
- 47 calls disagreed with the task-2 audit.

The fix is a stable sort. Now:
- Valid SSRCs and the video payload type match the audit on **889/889** calls.
- The IP/UDP features equal the old cache exactly on 789 calls. On the other 100, only `len_std` differs, by ≤ 2.3e-13 (floating-point summation order); the labels are identical.
- **Not done yet:** I have not rebuilt the IP/UDP cache, because the scratch grid used it. Rebuild it before the five-draw rerun.
- **v1:** the v1 code has the same sort. Its numbers cannot change beyond that rounding, so v1 is left unedited.

A regression test reproduces the bug: it fails without the fix and passes with it.

## Eligibility

Eligible means ≥ 90% of downlink bytes after startup are valid RTP, and at least one valid SSRC carries video. Onsets use the received label, shift +1.

| App | Calls | Built | Eligible | Onsets (calls with ≥ 1) | Excluded, and why |
|---|---|---|---|---|---|
| Meet | 300 | 299 | 299 | 45 (37) | 1 that fails to build in the IP/UDP setting too |
| Teams | 293 | 291 | 289 | 132 (87) | 2 build failures; 2 with label grids of 1 s and 5 s (no second after startup) |
| Webex | 300 | 299 | 298 | 21 (14) | 1 build failure; 1 with no valid RTP (byte share 0) |

No excluded call has an onset, so the RTP call set holds every onset of the IP/UDP set. Webex stays descriptive (14 calls with an onset). Per-call lists: `results/rtp/rtp_excluded_calls.csv` and `rtp_calls.csv`.

## Sanity checks (no model)

**Frames completed vs the received label** (eligible calls, seconds ≥ 10):

| | Meet | Teams | Webex |
|---|---|---|---|
| Pooled correlation, shift +1 | 0.96 | 0.90 | 0.93 |
| Pooled correlation, shifts 0 / +2 | 0.92 / 0.92 | 0.85 / 0.85 | 0.88 / 0.90 |
| Per-call median, shift +1 | 0.96 | 0.55 | 0.92 |
| Per-call median, shifts 0 / +2 | ≤ 0.40 | ≤ 0.26 | ≤ 0.01 |
| RTP frames per labelled frame | 0.98 | 1.03 | 1.04 |

- **Alignment:** frames line up with the label at +1 s, the same calibration as the label.
- **Teams per-call median (0.55):** this is mostly steady calls, not a counting error. Teams calls with a correlation below 0.5 (132 of 285) have a label SD of 0.85 fps, a median |frames − label| of 0.9 fps, and 95% of their seconds within 2 fps.
- **Label/stream mismatch to flag:** on 25 calls (Teams 13, Webex 11, Meet 1), RTP frames are ≥ 1.5× the label. Most of these have one video SSRC, and marker count = distinct timestamps. In the worst one the label reads 0 fps while 15–19 complete frames per second keep arriving. The Teams example plot shows the same thing: the label falls at the onset while RTP frames stay at 15/s.

**Distributions and missing rates** (`rtp_feature_distribution.csv`, `rtp_feature_ecdf.png`):
- **Missing rates:** at most 2.7% (Meet), 0.7% (Teams) and 0.3% (Webex). The missing values are frame sizes, frame gaps and jitter in seconds with no completed frame or no video packet.
- **RFC 3550 jitter, median:** 12.6 / 8.5 / 5.2 ms. The p90 is 103 / 67 / 68 ms; it is inflated by the spread of a frame's packets, which all share one timestamp.
- **Webex timestamps:** frames are stamped about 0.04 s apart but often arrive about 0.2 s apart (frame-gap ratio p90 = 5.8). Over a call the media-time and arrival-time totals agree, so this is how Webex stamps frames, not a clock error.

**Not yet decided — loss definition.** Eight Webex calls have a jump of more than 3000 sequence numbers on the same SSRC (RFC 3550's MAX_DROPOUT). Under the 200 ms loss rule each jump counts as about 3000 losses: 217,617 of Webex's 224,663 lost packets. I kept the definition; whether to adopt the RFC's resync rule is your call.

**Example plot.** `rtp_example_calls.png` shows the first eligible call with an onset per app: frames completed, the received label, and the downlink packet rate.

## Tests

**73 pass** (`python -m unittest discover -s tests`, from `v2/`). The 22 new ones are:
- **Sequence numbers:** the 16-bit wrap 65535 → 0.
- **Loss:** reordering within 200 ms is not lost (exactly 200 ms is still in time); a gap still open after 200 ms is counted once, including when the packet arrives late; a gap across the wrap is counted.
- **Duplicates:** counted separately.
- **Jitter:** 0 at constant delay; matches the hand-computed value 70.3857 on a known sequence; correct across a timestamp wrap.
- **Synthetic stream checks:** frame counts, frame gaps, and stream selection.
- **Causality:** synthetic and one real call.
- **IP/UDP identity:** identical under both settings (one real call per app).
- **Other:** the eligibility rule, the model guard, the arrival-order regression, and dictionary coverage.

## Feature dictionary

`FEATURE_DICTIONARY.md` has 96 rows, one per column, generated from `feature_dictionary.py`; a test checks it covers every feature column. No feature had to be renamed: the only name containing jitter or delay is `rtp_jitter_rfc3550_ms`. The dictionary states that the `iat_*` features are not delay or RFC jitter.
