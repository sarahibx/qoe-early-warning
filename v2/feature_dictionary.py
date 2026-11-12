"""Feature dictionary (E10): one row per feature column of the IP/UDP and RTP settings.

Source of truth for FEATURE_DICTIONARY.md (python feature_dictionary.py writes it); tests/test_feature_dictionary.py
checks that every column a call's feature matrix can hold has exactly one row. Row s = the 1-second bin
[t0+s, t0+s+1) of the label grid; every feature of row s uses packets that arrived by t0+s+1 only.
"""
from __future__ import annotations

from pathlib import Path

import rtp_features as RF

DOWN = "downlink packets of the IP/UDP setting (dst = identified client, src not) arriving in row s"

# name: (formula, window, unit, measures, does NOT measure)
BASE = {
    "pkts": ("count of " + DOWN, "1 s", "packets", "downlink packet rate",
             "frames, media type or loss; includes audio, RTCP, STUN and retransmitted packets"),
    "bytes": ("sum of udp.length over " + DOWN, "1 s", "bytes", "downlink UDP volume (rate in bytes/s)",
              "video bitrate or encoded frame size; includes all flows to the client and the 8-byte UDP header"),
    "len_mean": ("mean udp.length of " + DOWN + "; 0 if none", "1 s", "bytes", "average packet size",
                 "frame size (a frame spans several packets)"),
    "len_std": ("standard deviation of udp.length; 0 if fewer than 2 packets", "1 s", "bytes",
                "spread of packet sizes (mix of full video packets and small audio/control packets)",
                "frame-size variability"),
    "len_min": ("min udp.length; 0 if none", "1 s", "bytes", "smallest packet", "anything about frames"),
    "len_max": ("max udp.length; 0 if none", "1 s", "bytes", "largest packet (close to the MTU payload in video bursts)",
                "frame size"),
    "len_med": ("median udp.length; 0 if none", "1 s", "bytes", "typical packet size", "frame size"),
    "iat_mean": ("mean gap between consecutive downlink packets, over the gaps that end in row s (the first gap of a "
                 "second reaches back to the previous packet); 0 if none", "1 s (+ previous packet)", "s",
                 "average inter-arrival spacing of downlink packets at the client",
                 "end-to-end or one-way delay, delay variation or RFC 3550 jitter: no send times are known, and it "
                 "mixes sender pacing, all flows and network queuing"),
    "iat_std": ("standard deviation of those gaps; 0 if fewer than 2", "1 s (+ previous packet)", "s",
                "inter-arrival variability of downlink packets",
                "jitter in the RFC 3550 sense or delay variation (no RTP timestamps or send times are used)"),
    "iat_max": ("largest of those gaps; 0 if none", "1 s (+ previous packet)", "s",
                "longest silence between downlink packets ending in the second", "delay; freeze duration"),
    "bursts": ("number of downlink packets in row s whose gap to the previous downlink packet is > 5 ms "
               "(BURST_GAP_S): burst starts", "1 s", "count", "number of packet trains (heuristic)",
               "frames: one frame can span several trains and one train several frames"),
    "silent": ("1 if row s has no downlink packet, else 0", "1 s", "0/1", "complete downlink silence",
               "a video freeze (audio or control packets keep it 0)"),
    "up_pkts": ("count of uplink packets (src = client) in row s [variants combined/both only]", "1 s", "packets",
                "uplink packet rate", "anything about the received video"),
    "up_bytes": ("sum of udp.length of uplink packets [combined/both only]", "1 s", "bytes", "uplink volume",
                 "anything about the received video"),
    "up_down_ratio": ("up_bytes / (bytes + 1) [combined/both only]", "1 s", "ratio", "uplink/downlink byte balance",
                      "feedback or retransmission requests specifically"),
    "up_down_pkt_ratio": ("up_pkts / (pkts + 1) [both only]", "1 s", "ratio", "uplink/downlink packet balance",
                          "feedback or retransmission requests specifically"),
}
CONTEXT_BASE = ("pkts", "bytes", "bursts", "iat_mean")      # qoe_common.add_context
TRANSFORMS = {
    "rel10": ("x[s] / median(x[s-10..s-1]) (>= 3 seconds; 1.0 if undefined)", "10 previous s + s", "ratio",
              "change of x against its recent level"),
    "m3": ("mean of x[s-2..s]", "3 s", "unit of x", "short-term level of x"),
    "m5": ("mean of x[s-4..s]", "5 s", "unit of x", "level of x over 5 s"),
    "std5": ("standard deviation of x[s-4..s] (>= 2 values)", "5 s", "unit of x", "short-term variability of x"),
    "slope5": ("(x[s] - x[s-4]) / 4", "5 s", "unit of x per s", "short-term trend of x"),
}
VID = ("video streams of row s (task-2 validity rule and video payload type = largest mean packet size, both "
       "decided from the packets that arrived by the end of row s)")
RTP = {
    "rtp_frames": ("number of distinct (SSRC, RTP timestamp) on the " + VID + " whose first marker-bit packet arrived "
                   "in row s", "1 s", "frames", "frames whose last packet (marker) reached the client",
                   "decoded or rendered frames: a frame can be incomplete (lost packets) or dropped by the decoder"),
    "rtp_frame_bytes_mean": ("mean over the frames completed in row s of the udp.length sum of that frame's "
                             "non-duplicate packets that arrived by the end of row s; NaN if no frame", "1 s", "bytes",
                             "received size of completed frames", "encoded frame size if packets were lost or arrive "
                             "after the row (UDP and RTP headers included)"),
    "rtp_frame_bytes_max": ("max of the same frame sizes; NaN if no frame", "1 s", "bytes", "largest completed frame "
                            "(key frames)", "encoded frame size (see rtp_frame_bytes_mean)"),
    "rtp_frame_gap_media_s": ("mean over frames completed in row s of (RTP timestamp - timestamp of the previous "
                              "completed frame of the same SSRC, 32-bit unwrapped) / 90000; NaN if none", "1 s (+ previous "
                              "frame)", "s", "frame spacing in the sender's media clock",
                              "capture spacing necessarily (Webex stamps frames ~0.04 s apart while they arrive ~0.2 s "
                              "apart; the totals agree)"),
    "rtp_frame_gap_arrival_s": ("mean over the same frames of the arrival-time gap between their marker packets; NaN "
                                "if none", "1 s (+ previous frame)", "s", "frame spacing as received",
                                "delay; it mixes sender pacing and network effects"),
    "rtp_frame_gap_ratio": ("rtp_frame_gap_arrival_s / rtp_frame_gap_media_s; NaN if the media gap <= 0", "1 s",
                            "ratio", "whether frames arrive further apart (> 1) or closer (< 1) than stamped",
                            "one-way delay or its trend"),
    "rtp_lost": ("sequence numbers (per video SSRC, 16-bit unwrapped) still missing 200 ms after a later number "
                 "arrived, counted once, in the row in which they become 200 ms overdue", "1 s (state since call "
                 "start or the last restart)", "packets", "sequence gaps that stay open > 200 ms",
                 "network loss exactly: packets later recovered by retransmission or FEC are counted; jumps that are "
                 "discontinuities (rtp_restarts: RFC restarts and the rate rule) are not loss; a forward jump > 100 "
                 "that the stream could have sent in its gap (<= 2 x rate x gap) still counts in full"),
    "rtp_out_of_order": ("arrivals in row s of a number below the highest seen so far, not received before",
                         "1 s (state)", "packets", "reordering and late arrivals", "loss"),
    "rtp_duplicates": ("arrivals in row s of a number already received", "1 s (state)", "packets",
                       "duplicated packets", "retransmissions in general (RTX uses another SSRC/payload type); a re-sent "
                       "number > 100 below the highest restarts the stream (rtp_restarts) and is then not a duplicate"),
    "rtp_restarts": ("sequence discontinuities in row s on the video streams, two kinds: (a) RFC 3550 A.1 restarts, a "
                     "step > 3000 forward (MAX_DROPOUT) or > 100 backward (MAX_MISORDER) on one SSRC; (b) the rate rule, "
                     "a forward step d > 100 with d > 2 x r x g, g = arrival gap since that SSRC's previous packet, r = its "
                     "packets in the 5 s before the gap (ending at the previous packet) / 5, in packets per second (more "
                     "numbers skipped than the stream could have sent in the gap); either resets that stream's sequence state, the jump counts no loss and gaps "
                     "still pending are dropped", "1 s (state; r: 5 s before the gap)", "count",
                     "sequence discontinuities (stream restarts, renumbering or switches behind one SSRC)",
                     "loss, or the reason for the jump (layer switch, sender restart); in the first 5 s of a stream r "
                     "counts only the packets so far (still divided by 5), so the rule fires more readily there; no "
                     "RFC probation: one re-sent old packet > 100 below the highest restarts the stream and the next "
                     "normal packet is a second discontinuity (a 'ping-pong' pair; 285 pairs in 14 Webex calls)"),
    "rtp_other_pt_pkts": ("packets in row s of valid SSRCs whose payload type is not the video one", "1 s", "packets",
                          "traffic on the other payload types (e.g. audio, a second video codec, RTX or FEC)",
                          "retransmissions: the payload-type mapping is not known from the capture"),
    "rtp_other_pt_bytes": ("udp.length sum of those packets", "1 s", "bytes", "volume on the other payload types",
                           "retransmissions (see rtp_other_pt_pkts)"),
    "rtp_jitter_rfc3550_ms": ("RFC 3550 A.8 interarrival jitter per video SSRC: D = (R_i - R_{i-1}) - (S_i - S_{i-1}), "
                              "R = arrival time x 90000, S = RTP timestamp, J += (|D| - J)/16 over every packet in "
                              "arrival order; the last J in row s of each SSRC with a packet in it, max over SSRCs, / 90; "
                              "NaN if no video packet", "1 s (state since call start)", "ms",
                              "RFC 3550 interarrival jitter of the video stream",
                              "end-to-end delay; for video the packets of one frame share a timestamp, so the pacing "
                              "of a frame's packets raises J"),
}
RTP_FLAG = {
    "rtp_no_video": ("1 if row s has no video stream yet (" + VID + " is empty: no SSRC valid so far), else 0; in "
                     "such rows every other RTP column (base and transforms) is 0", "state since call start", "0/1",
                     "that the RTP features of the row carry no information yet",
                     "anything about the received video (no context transforms)"),
}
RTP_TRANSFORMS = ("m3", "m5", "std5", "slope5")             # rtp_features.rtp_context
assert list(RTP) == RF.RTP_BASE
assert list(RTP_FLAG) == RF.RTP_FLAGS


def rows():
    out = []
    for k, (f, w, u, m, n) in BASE.items():
        out.append(("IP/UDP", k, f, w, u, m, n))
        if k in CONTEXT_BASE:
            for t, (tf, tw, tu, tm) in TRANSFORMS.items():
                out.append(("IP/UDP", f"{k}_{t}", tf.replace("x", k), tw, tu.replace("x", k), tm.replace("x", k),
                            f"as {k}"))
    for k, (f, w, u, m, n) in RTP.items():
        out.append(("RTP", k, f, w, u, m, n))
        for t in RTP_TRANSFORMS:
            tf, tw, tu, tm = TRANSFORMS[t]
            out.append(("RTP", f"{k}_{t}", tf.replace("x", k) + " (NaN seconds skipped; remaining NaN -> 0)", tw,
                        tu.replace("x", k), tm.replace("x", k), f"as {k}"))
    for k, (f, w, u, m, n) in RTP_FLAG.items():
        out.append(("RTP", k, f, w, u, m, n))
    return out


def names():
    return [r[1] for r in rows()]


def write(path="FEATURE_DICTIONARY.md"):
    hdr = ["setting", "name", "formula", "window", "unit", "what it measures", "what it does NOT measure"]
    lines = ["# Feature dictionary (E10)", "",
             "Generated by `feature_dictionary.py`; `tests/test_feature_dictionary.py` checks that every feature column "
             "has one row. Row s is the 1-second bin [t0+s, t0+s+1) of the label grid; every feature of row s uses only "
             "packets that arrived by t0+s+1. Primary variant: downlink (`--variant down`); up_* exist only in the "
             "combined/both variants. `--setting rtp` = all IP/UDP columns unchanged + the RTP columns; the RTP stream "
             "selection (valid SSRCs, video payload type) is decided per row from the packets seen so far; only the "
             "eligibility rule (which calls are studied) uses the whole call, and the client address is identified "
             "from the whole call (assumption: an observer on the client's access link knows its client). No feature "
             "name says "
             "jitter or delay except `rtp_jitter_rfc3550_ms`, the RFC 3550 one.", "",
             "| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
    for r in rows():
        lines.append("| " + " | ".join(str(x).replace("|", "\\|") for x in r) + " |")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(rows())


if __name__ == "__main__":
    print("rows:", write())
