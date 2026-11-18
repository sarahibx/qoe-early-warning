"""RTP features (--setting rtp): sequence unwrapping, loss / reordering / duplicates, RFC 3550 jitter, frame
counting, causality, and IP/UDP features identical under both settings. No model is trained here.

Run: python -m unittest discover -s tests -v
"""
import argparse
import os
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import qoe_common as Q  # noqa: E402
import rtp_features as RF  # noqa: E402

MANIFEST = Path(os.environ.get("QOE_MANIFEST", ROOT.parent / "manifest.csv"))

def _data_available(manifest):
    """True only if the manifest exists AND the first call's files exist.
    A manifest copied from another machine points at that machine's disk, so existence of the CSV alone is not enough."""
    import csv
    try:
        with open(manifest, newline="", encoding="utf-8") as f:
            row = next(csv.DictReader(f))
        return Path(row["net_csv"]).exists() and Path(row["label_path"]).exists()
    except (OSError, StopIteration, KeyError):
        return False



def ev(seq, t):
    e = RF.seq_events(np.array(seq) % 65536, np.array(t, float))
    return len(e["lost"]), len(e["ooo"]), len(e["dup"]), e


def stream_100pps(seconds, start=0):
    """A gap-free stream at 100 packets/s: sequence numbers start, start+1, ... (16-bit) at t = k / 100."""
    k = np.arange(int(round(seconds * 100)))
    return (start + k) % 65536, k / 100.0


class Sequence(unittest.TestCase):
    def test_16bit_wrap(self):
        seq = [65533, 65534, 65535, 0, 1, 2]
        lost, ooo, dup, _ = ev(seq, np.arange(6) * 0.01)
        self.assertEqual((lost, ooo, dup), (0, 0, 0))
        self.assertEqual(list(RF.unwrap(np.array(seq), 16)), list(range(65533, 65539)))

    def test_reorder_within_200ms_is_not_lost(self):
        lost, ooo, dup, _ = ev([1, 2, 4, 3, 5], [0.00, 0.01, 0.02, 0.07, 0.08])
        self.assertEqual((lost, ooo, dup), (0, 1, 0))

    def test_reorder_exactly_at_200ms_is_in_time(self):
        lost, ooo, _, _ = ev([1, 2, 4, 3], [0.0, 0.01, 0.02, 0.22])
        self.assertEqual((lost, ooo), (0, 1))

    def test_gap_open_after_200ms_counted_once(self):
        # 3 never arrives; later packets keep arriving
        lost, ooo, dup, e = ev([1, 2, 4, 5, 6, 7], [0.0, 0.01, 0.02, 0.5, 0.9, 1.3])
        self.assertEqual((lost, ooo, dup), (1, 0, 0))
        self.assertAlmostEqual(e["lost"][0], 0.22)                # declared when 200 ms overdue
        # 3 arrives late (after it was declared lost): still one loss, plus one out-of-order arrival
        lost, ooo, dup, _ = ev([1, 2, 4, 5, 3, 6], [0.0, 0.01, 0.02, 0.1, 0.4, 0.5])
        self.assertEqual((lost, ooo, dup), (1, 1, 0))

    def test_gap_across_the_wrap(self):
        lost, ooo, _, _ = ev([65534, 65535, 1, 2], [0.0, 0.01, 0.5, 0.6])   # 0 missing
        self.assertEqual((lost, ooo), (1, 0))

    def test_restart_forward_jump_above_3000(self):
        e = RF.seq_events(np.array([10, 11, 12, 12 + 3001, 12 + 3002]), np.arange(5) * 0.01)
        self.assertEqual((len(e["lost"]), len(e["restarts"])), (0, 1))

    def test_forward_jump_of_2999_counts_losses(self):
        # 100 pkt/s for 6 s, then a 20 s gap: the stream could have sent 2000 packets (bound 2 x 2000 > 2999),
        # so the rate rule does not fire and the jump is below MAX_DROPOUT
        seq, t = stream_100pps(6.0, start=10)
        e = RF.seq_events(np.r_[seq, seq[-1] + 2999, seq[-1] + 3000], np.r_[t, t[-1] + 20, t[-1] + 20.01])
        self.assertEqual((len(e["lost"]), len(e["restarts"])), (2998, 0))   # the 2998 skipped numbers never arrive

    def test_restart_backward_jump_above_100(self):
        e = RF.seq_events(np.array([500, 501, 502, 401, 402]), np.arange(5) * 0.01)
        self.assertEqual((len(e["restarts"]), len(e["ooo"]), len(e["lost"])), (1, 0, 0))
        e = RF.seq_events(np.array([500, 501, 502, 402, 503]), np.arange(5) * 0.01)   # back 100: out of order
        self.assertEqual((len(e["restarts"]), len(e["ooo"])), (0, 1))

    def test_restart_resets_state(self):
        # 3 missing before the restart, restart 0.1 s later (gap not yet 200 ms overdue): dropped, not lost;
        # after the restart numbers continue from the new base and duplicates/gaps work as usual
        e = RF.seq_events(np.array([1, 2, 4, 9000, 9001, 9001, 9003]), np.array([0, .01, .02, .12, .13, .14, .5]))
        self.assertEqual((len(e["restarts"]), len(e["dup"])), (1, 1))
        self.assertEqual(list(np.round(e["lost"], 3)), [0.7])               # 9002, due at 0.5 + 0.2
        seq, t = stream_100pps(6.0, start=65535 - 599)                  # ends at 65535; then +2001 across the wrap
        self.assertEqual(seq[-1], 65535)
        e = RF.seq_events(np.r_[seq, 2000, 2001], np.r_[t, t[-1] + 15, t[-1] + 15.01])   # 15 s gap: could send 1500
        self.assertEqual((len(e["restarts"]), len(e["lost"])), (0, 2000))       # 0 .. 1999 missing

    def test_duplicates_counted_separately(self):
        lost, ooo, dup, e = ev([1, 2, 2, 3, 3, 3], np.arange(6) * 0.01)
        self.assertEqual((lost, ooo, dup), (0, 0, 3))
        self.assertEqual(list(e["dup_mask"]), [False, False, True, False, True, True])
        lost, ooo, dup, _ = ev([1, 3, 2, 2], [0.0, 0.01, 0.02, 0.03])        # a reordered packet duplicated
        self.assertEqual((lost, ooo, dup), (0, 1, 1))


class JumpRule(unittest.TestCase):
    """Task 7: a forward jump d > 100 with d > 2 x (packets/s over the 5 s before the gap) x (arrival gap) is a
    discontinuity (counted in restarts, no loss); the 3000 / 100 RFC restart rule is unchanged."""

    def test_2000_after_50ms_at_100pps_is_a_discontinuity(self):
        seq, t = stream_100pps(6.0)
        e = RF.seq_events(np.r_[seq, seq[-1] + 2000, seq[-1] + 2001], np.r_[t, t[-1] + 0.05, t[-1] + 0.06])
        self.assertEqual((len(e["lost"]), len(e["restarts"]), len(e["discont"])), (0, 1, 1))
        j = e["jumps"][0]
        self.assertEqual(j["step"], 2000)
        self.assertAlmostEqual(j["gap_s"], 0.05)
        self.assertAlmostEqual(j["rate_pps"], 100.0, delta=0.25)        # 500-501 packets in [t - 5, t], t = 5.99
        self.assertAlmostEqual(j["could_send"], j["rate_pps"] * 0.05)
        self.assertTrue(j["discontinuity"])

    def test_20_after_500ms_at_100pps_is_still_loss(self):
        seq, t = stream_100pps(6.0)
        e = RF.seq_events(np.r_[seq, seq[-1] + 20, seq[-1] + 21], np.r_[t, t[-1] + 0.5, t[-1] + 0.51])
        self.assertEqual((len(e["lost"]), len(e["restarts"]), len(e["discont"])), (19, 0, 0))
        self.assertEqual(e["jumps"], [])                                  # a step of 20 is below the 100 floor

    def test_jump_the_stream_could_have_sent_is_loss(self):
        seq, t = stream_100pps(6.0)                                       # 500 skipped in a 3 s gap: could send 300
        e = RF.seq_events(np.r_[seq, seq[-1] + 501], np.r_[t, t[-1] + 3.0])
        self.assertEqual((len(e["lost"]), len(e["restarts"])), (500, 0))
        self.assertFalse(e["jumps"][0]["discontinuity"])
        e = RF.seq_events(np.r_[seq, seq[-1] + 701], np.r_[t, t[-1] + 3.0])   # 701 > 2 x 300.6: discontinuity
        self.assertEqual((len(e["lost"]), len(e["restarts"])), (0, 1))

    def test_rfc_restart_takes_precedence(self):
        seq, t = stream_100pps(6.0)
        e = RF.seq_events(np.r_[seq, seq[-1] + 3001], np.r_[t, t[-1] + 100.0])   # could send 10000, still a restart
        self.assertEqual((len(e["lost"]), len(e["restarts"]), len(e["discont"]), len(e["jumps"])), (0, 1, 0, 0))


class NoVideo(unittest.TestCase):
    def test_rows_before_the_video_stream_are_zero_and_flagged(self):
        """No SSRC is valid before 50 packets: those rows have every RTP feature 0 and rtp_no_video = 1; from the
        first row with a video stream on, rtp_no_video = 0 and the features are as computed."""
        rows = [dict(time=1000.0 + 5.0 + k / 30, length=1200.0, ssrc="0xv", seq=k, ts=(k // 3) * 3000, pt=102.0,
                     marker=float(k % 3 == 2)) for k in range(25 * 30)]          # 30 pkt/s from t = 5 s
        dn = pd.DataFrame(rows)
        R = RF.rtp_second_features(dn, 1000.0, 30)
        sel = RF.causal_selection(dn, 1000.0, 30)
        nov = np.array([s["video_pt"] is None for s in sel])
        self.assertEqual(int(nov.sum()), 6)                               # rows 0-5: < 50 packets by their end
        np.testing.assert_array_equal(R["rtp_no_video"].to_numpy(), nov.astype(float))
        self.assertFalse(R.loc[nov].isna().any().any())
        self.assertTrue((R.loc[nov, RF.RTP_BASE] == 0).all().all())
        self.assertEqual(R["rtp_frames"].iloc[10], 10)
        self.assertTrue(np.isfinite(R["rtp_jitter_rfc3550_ms"].iloc[10]))
        C = RF.rtp_context(R)
        self.assertEqual([c for c in C.columns if c.startswith("rtp_no_video")], ["rtp_no_video"])   # no transforms
        self.assertTrue((C.loc[nov].drop(columns="rtp_no_video") == 0).all().all())


class Jitter(unittest.TestCase):
    def test_constant_delay_gives_zero(self):
        ts = np.arange(50) * 3000 + 123456
        t = (ts - ts[0]) / 90000.0 + 0.137                           # constant 137 ms transit
        np.testing.assert_allclose(RF.rfc3550_jitter(t, ts), 0.0, atol=1e-6)

    def test_hand_computed(self):
        S = np.array([0, 3000, 6000, 9000])
        R = np.array([0, 3300, 5700, 9000])                            # arrivals in 90 kHz units
        # D = 300, -600, 300 -> J = 300/16; + (600 - J)/16; + (300 - J)/16
        j1 = 300 / 16
        j2 = j1 + (600 - j1) / 16
        j3 = j2 + (300 - j2) / 16
        np.testing.assert_allclose(RF.rfc3550_jitter(R / 90000.0, S), [0, j1, j2, j3], rtol=1e-12)
        self.assertAlmostEqual(j3, 70.3857421875)

    def test_timestamp_wrap(self):
        ts = (np.arange(10) * 3000 + 2 ** 32 - 9000) % 2 ** 32
        t = np.arange(10) * 3000 / 90000.0
        np.testing.assert_allclose(RF.rfc3550_jitter(t, ts), 0.0, atol=1e-6)


def synthetic_call(seed=0, n=40, t0=1000.0, fps=20, drop=0.01, swap=0.01, dup=0.01):
    """Downlink video SSRC (pt 102, 4 packets per frame, marker on the last) + an audio SSRC (pt 111) + uplink
    packets; random loss, adjacent swaps and duplicates (1% each, so the video SSRC stays valid under the task-2
    rule of >= 90% +1 sequence steps). Columns as load_packets returns them."""
    rng = np.random.default_rng(seed)
    rows = []
    seq = 65500                                                    # wraps during the call
    for f in range(int(n * fps)):
        tf = t0 + f / fps + rng.uniform(0, 0.01)
        for p in range(4):
            rows.append(dict(time=tf + p * 0.002 + rng.uniform(0, 0.001), length=1100.0, down=True,
                             rtp_ssrc="0xaaaa", rtp_seq=seq % 65536, rtp_ts=(f * 4500 + 7) % 2 ** 32,
                             rtp_pt=102.0, rtp_marker=float(p == 3)))
            seq += 1
    for k in range(n * 50):
        rows.append(dict(time=t0 + k * 0.02 + 0.001, length=120.0, down=True, rtp_ssrc="0xbbbb", rtp_seq=k % 65536,
                         rtp_ts=k * 960, rtp_pt=111.0, rtp_marker=0.0))
    for k in range(n * 30):
        rows.append(dict(time=t0 + k / 30, length=200.0, down=False, rtp_ssrc="0xcccc", rtp_seq=k, rtp_ts=k,
                         rtp_pt=102.0, rtp_marker=0.0))
    df = pd.DataFrame(rows).sort_values("time").reset_index(drop=True)
    keep = rng.random(len(df)) > drop
    df = df[keep].reset_index(drop=True)
    t = df["time"].to_numpy().copy()
    for i in np.flatnonzero(rng.random(len(df) - 1) < swap):      # swap arrival times of neighbours
        t[i], t[i + 1] = t[i + 1], t[i]
    df["time"] = t
    extra = df[rng.random(len(df)) < dup].copy()
    extra["time"] += 0.003
    df = pd.concat([df, extra]).sort_values("time", kind="stable").reset_index(drop=True)
    df["src"] = np.where(df["down"], "relay", "client")
    df["dst"] = np.where(df["down"], "client", "relay")
    return df, t0, n


class Synthetic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pk, cls.t0, cls.n = synthetic_call()
        cls.dn = RF.downlink_rtp(cls.pk)
        cls.sel = RF.select_streams(cls.dn)
        cls.R = RF.rtp_second_features(cls.dn, cls.t0, cls.n)              # causal stream selection (default)
        cls.R_fixed = RF.rtp_second_features(cls.dn, cls.t0, cls.n, cls.sel)

    def test_stream_selection(self):
        self.assertEqual(self.sel["video_pt"], 102)
        self.assertEqual(self.sel["video_ssrcs"], ["0xaaaa"])
        self.assertEqual(sorted(self.sel["valid_ssrcs"]), ["0xaaaa", "0xbbbb"])     # uplink SSRC not used

    def test_frames_completed_counts_marker_timestamps(self):
        dn = self.dn[(self.dn.ssrc == "0xaaaa") & (self.dn.marker == 1)].drop_duplicates("ts")
        expect = np.bincount(np.floor(dn.time - self.t0).astype(int), minlength=self.n)[:self.n]
        np.testing.assert_array_equal(self.R["rtp_frames"].to_numpy(), expect)
        self.assertTrue(16 <= np.median(expect) <= 20)

    def test_frame_gaps_media_time(self):
        m = self.R["rtp_frame_gap_media_s"].dropna()
        self.assertAlmostEqual(float(m.median()), 0.05, delta=0.01)     # 4500 / 90000 per frame
        a = self.R["rtp_frame_gap_arrival_s"].dropna()
        self.assertAlmostEqual(float(a.median()), 0.05, delta=0.01)
        self.assertAlmostEqual(float(self.R["rtp_frame_gap_ratio"].median()), 1.0, delta=0.15)

    def test_other_payload_type_is_audio(self):
        self.assertAlmostEqual(float(self.R["rtp_other_pt_pkts"].iloc[5:].median()), 50, delta=5)

    def test_causality_dropping_later_packets(self):
        """Stream selection NOT held fixed: it is re-derived from the truncated packets. Every row s is unchanged
        when all packets after the end of row s are dropped -- raw features and the context transforms."""
        full = RF.rtp_context(self.R)
        for s in (0, 3, 12, 25, 39):
            cut = self.dn[self.dn["time"] < self.t0 + s + 1]
            Rs = RF.rtp_second_features(cut, self.t0, self.n)
            pd.testing.assert_frame_equal(Rs.iloc[:s + 1], self.R.iloc[:s + 1], check_exact=True, obj=f"raw s={s}")
            pd.testing.assert_frame_equal(RF.rtp_context(Rs).iloc[:s + 1], full.iloc[:s + 1], check_exact=True,
                                          obj=f"context s={s}")

    def test_causal_selection_matches_whole_call_on_a_stable_stream(self):
        sel_rows = RF.causal_selection(self.dn, self.t0, self.n)
        a = RF.selection_agreement(sel_rows, self.sel)
        self.assertEqual((a["rtp_sel_same_video"], a["rtp_sel_rows"]), (self.n - 10, self.n - 10))
        pd.testing.assert_frame_equal(self.R.iloc[2:], self.R_fixed.iloc[2:], check_exact=True)

    def test_eligibility_rule(self):
        e = RF.eligibility(self.dn, self.sel, self.t0, self.n)
        self.assertTrue(e["rtp_eligible"])
        junk = self.dn.copy()
        junk.loc[junk.ssrc == "0xbbbb", "length"] = 30000.0       # audio SSRC made invalid below -> share drops
        sel = dict(self.sel, valid_ssrcs=["0xaaaa"])
        e = RF.eligibility(junk, sel, self.t0, self.n)
        self.assertFalse(e["rtp_eligible"])
        self.assertIn("byte share", e["rtp_exclusion"])


class CausalSelection(unittest.TestCase):
    def test_stream_that_appears_later_is_used_only_from_then_on(self):
        """A small-packet stream (pt 111) alone for 20 s, then a large-packet stream (pt 102) starts: the video
        payload type is 111 until the large stream is valid (50 packets), 102 afterwards; the whole-call choice
        is 102 from the start."""
        rows = []
        for k in range(40 * 50):                                           # 50 pkt/s for 40 s
            rows.append(dict(time=1000.0 + k * 0.02, length=150.0, ssrc="0xa", seq=k, ts=k * 960, pt=111.0, marker=0.0))
        for k in range(20 * 30):                                           # 30 pkt/s from t = 20 s
            rows.append(dict(time=1020.005 + k / 30, length=1200.0, ssrc="0xv", seq=k, ts=(k // 3) * 3000, pt=102.0,
                             marker=float(k % 3 == 2)))
        dn = pd.DataFrame(rows).sort_values("time", kind="stable").reset_index(drop=True)
        sel = RF.select_streams(dn)
        self.assertEqual(sel["video_pt"], 102)
        rs = RF.causal_selection(dn, 1000.0, 40)
        self.assertEqual(rs[15]["video_pt"], 111)
        self.assertEqual(rs[20]["video_pt"], 111)                          # 30 packets of 0xv: not valid yet
        self.assertEqual(rs[21]["video_pt"], 102)                          # 60 packets: valid
        self.assertEqual(rs[25]["video"], frozenset({"0xv"}))
        R = RF.rtp_second_features(dn, 1000.0, 40)
        self.assertEqual(R["rtp_other_pt_pkts"].iloc[15], 0)               # only one valid stream, it is video
        self.assertEqual(R["rtp_other_pt_pkts"].iloc[25], 50)              # audio-like stream is "other" now
        self.assertEqual(R["rtp_frames"].iloc[25], 10)
        a = RF.selection_agreement(rs, sel)
        self.assertEqual(a["rtp_sel_same_video"], 40 - 21)


_TWO_VIDEO_SSRCS = r'''
import hashlib, sys
import numpy as np, pandas as pd
sys.path.insert(0, sys.argv[1])
import rtp_features as RF
rng = np.random.default_rng(3)
rows = []
for j, s in enumerate(["0x1f00a", "0x2b11c", "0x3c22e", "0x4d330"]):      # four video SSRCs active in the same seconds
    t, ts = 1000.0 + j * 0.003, 0
    for k in range(400):
        t += rng.uniform(0.02, 0.09)
        ts += int(rng.integers(1500, 6000))
        rows.append(dict(time=t, length=1100.0, ssrc=s, seq=k, ts=ts, pt=102.0, marker=1.0))
dn = pd.DataFrame(rows).sort_values("time", kind="stable").reset_index(drop=True)
R = RF.rtp_second_features(dn, 1000.0, 20)
print(hashlib.sha1(np.nan_to_num(R.to_numpy(float), nan=-1.0).tobytes()).hexdigest())
'''


class HashSeedIndependence(unittest.TestCase):
    def test_features_do_not_depend_on_string_hashing(self):
        """Found in the clean-checkout reproduction (2026-11-18): frames of several video SSRCs were gathered in set
        order, which follows Python's per-process string hashing, so the per-second gap means differed in the last
        bits between runs. The features must be bit-identical under every hash seed."""
        import subprocess
        out = set()
        for seed in ("0", "1", "2", "3", "4", "5"):
            r = subprocess.run([sys.executable, "-c", _TWO_VIDEO_SSRCS, str(ROOT)], capture_output=True, text=True,
                               env=dict(os.environ, PYTHONHASHSEED=seed), check=True)
            out.add(r.stdout.strip())
        self.assertEqual(len(out), 1, out)


class MixedPayloadTypes(unittest.TestCase):
    def test_one_ssrc_two_payload_types_share_one_sequence_space(self):
        """Bug found while checking the restart rule (2026-10-21): Meet sends payload types 99 and 46 on one SSRC
        with one sequence space; tracking sequence numbers per (SSRC, payload type) invented gaps. Sequence state
        is per SSRC: an interleaved, gap-free stream has no loss, no reordering."""
        rows = []
        for k in range(30 * 40):                                           # 40 pkt/s for 30 s
            big = k % 4 != 3
            rows.append(dict(time=1000.0 + k * 0.025, length=900.0 if big else 120.0, ssrc="0xm", seq=k % 65536,
                             ts=(k // 4) * 2250, pt=99.0 if big else 46.0, marker=float(k % 4 == 2)))
        dn = pd.DataFrame(rows)
        R = RF.rtp_second_features(dn, 1000.0, 30)
        self.assertEqual(RF.select_streams(dn)["video_pt"], 99)
        self.assertEqual((R["rtp_lost"].sum(), R["rtp_out_of_order"].sum(), R["rtp_restarts"].sum()), (0, 0, 0))
        self.assertEqual(R["rtp_frames"].iloc[5], 10)


class ArrivalOrder(unittest.TestCase):
    def test_tied_capture_times_keep_csv_order(self):
        """Bug found by the sanity check (2026-10-20): the capture CSVs are not time-ordered (e.g. 313 time
        decreases in one Webex file), and the unstable time sort then shuffled packets with equal capture times,
        breaking sequence order. load_packets must sort by time and keep the CSV order on ties."""
        import tempfile
        n = 2000
        t = 1000.0 + np.repeat(np.arange(n // 4) * 0.01, 4)           # every 4 packets share one capture time
        df = pd.DataFrame({"frame.time_epoch": t, "ip.src": "relay", "ip.dst": "client", "udp.length": 1000,
                           "rtp.ssrc": "0xaaaa", "rtp.timestamp": 0, "rtp.seq": np.arange(n) % 65536,
                           "rtp.p_type": 102, "rtp.marker": 0})
        df.loc[::50, ["ip.src", "ip.dst"]] = ["client", "stun"]          # a second peer so the client is found
        order = np.random.default_rng(1).permutation(n // 4)               # tie groups written out of time order
        df = df.iloc[(order[:, None] * 4 + np.arange(4)).ravel()]
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "c.csv"
            df.to_csv(p, index=False)
            pk, _ = Q.load_packets(p, hashed_client=True)
        dn = RF.downlink_rtp(pk)
        self.assertTrue(np.all(np.diff(dn["seq"].to_numpy()) > 0))


class Guard(unittest.TestCase):
    def test_model_scripts_refuse_rtp(self):
        ap = Q.add_protocol_args(argparse.ArgumentParser())
        with self.assertRaises(SystemExit):
            Q.protocol_from_args(ap.parse_args(["--setting", "rtp"]))
        self.assertEqual(Q.protocol_from_args(ap.parse_args([]))["setting"], "ipudp")


@unittest.skipUnless(_data_available(MANIFEST), f"real data not available ({MANIFEST})")
class RealCalls(unittest.TestCase):
    def test_ipudp_features_identical_under_both_settings(self):
        man = Q.read_manifest(MANIFEST)
        man = man[man.dataset == "in_lab"].sort_values("call_id")
        for app in ("meet", "teams", "webex"):
            row = man[man.app == app].iloc[0]
            with self.subTest(app=app):
                a = Q.build_call(row, False, variant="down", setting="ipudp")
                b = Q.build_call(row, False, variant="down", setting="rtp")
                pd.testing.assert_frame_equal(b.X[a.X.columns], a.X, check_exact=True)
                np.testing.assert_array_equal(a.fps, b.fps)
                self.assertTrue(set(b.X.columns) - set(a.X.columns) <= {c for c in b.X.columns if c.startswith("rtp_")})
                self.assertFalse(any(c.startswith("rtp_") for c in a.X.columns))

    def test_causality_on_a_real_call(self):
        man = Q.read_manifest(MANIFEST)
        row = man[(man.dataset == "in_lab") & (man.app == "teams")].sort_values("call_id").iloc[0]
        pk, _ = Q.load_packets(row.net_csv, hashed_client=True)
        lab = Q.load_labels(row.label_path, Q.label_mode())
        t0, n = float(lab["t"].iloc[0]), len(lab)
        dn = RF.downlink_rtp(pk)
        sel = RF.select_streams(dn)
        R = RF.rtp_second_features(dn, t0, n)                             # causal selection, not fixed
        for s in (0, 15, n // 2):
            Rs = RF.rtp_second_features(dn[dn["time"] < t0 + s + 1], t0, n)
            pd.testing.assert_frame_equal(Rs.iloc[:s + 1], R.iloc[:s + 1], check_exact=True)


if __name__ == "__main__":
    unittest.main()
