"""Ground rule 1: a feature at second s may only use packets with time < t0 + s + 1.

Method: build packets, recompute features after replacing every packet that arrives after second c
with different random packets, and require that feature rows 0..c are unchanged. A deliberately
non-causal feature (centred rolling mean) must FAIL the same check, so the test can detect leakage.

Run: python -m unittest discover -s tests -v
"""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import qoe_common as Q  # noqa: E402

N_SEC = 45


def make_packets(rng, t_lo, t_hi, rate, scale=1.0):
    n = int(rate * (t_hi - t_lo))
    t = np.sort(rng.uniform(t_lo, t_hi, n))
    return pd.DataFrame(dict(
        time=t,
        length=np.minimum(rng.integers(60, 1400, n) * scale, 1500).astype(float),
        down=rng.random(n) < 0.8,
        rtp_ts=rng.integers(0, 2 ** 31, n).astype(float),
        rtp_seq=(np.arange(n) * rng.integers(1, 3)).astype(float),
        rtp_marker=rng.integers(0, 2, n).astype(float),
    ))


def with_future_replaced(pk, rng, c):
    """Keep packets before second c+1, replace everything after with different traffic."""
    past = pk[pk["time"] < c + 1]
    future = make_packets(rng, c + 1, N_SEC, rate=rng.integers(5, 200), scale=rng.uniform(0.3, 1.5))
    return pd.concat([past, future]).sort_values("time").reset_index(drop=True)


def causal_features(pk, with_rtp):
    return Q.add_context(Q.second_features(pk, 0.0, N_SEC, with_rtp=with_rtp))


def noncausal_features(pk, with_rtp):
    F = Q.second_features(pk, 0.0, N_SEC, with_rtp=with_rtp)
    F["bytes_centered"] = F["bytes"].rolling(5, center=True, min_periods=1).mean()
    return F


def leaks(feature_fn, with_rtp, trials=12):
    """True if changing packets after second c changes any feature row at or before c."""
    for seed in range(trials):
        rng = np.random.default_rng(seed)
        pk = make_packets(rng, 0, N_SEC, rate=rng.integers(20, 120))
        c = int(rng.integers(12, N_SEC - 12))
        a = feature_fn(pk, with_rtp)
        b = feature_fn(with_future_replaced(pk, rng, c), with_rtp)
        if not np.allclose(a.iloc[: c + 1].to_numpy(float), b.iloc[: c + 1].to_numpy(float)):
            return True
    return False


class CausalFeatures(unittest.TestCase):
    def test_ipudp_features_are_causal(self):
        self.assertFalse(leaks(causal_features, with_rtp=False))

    def test_rtp_features_are_causal(self):
        self.assertFalse(leaks(causal_features, with_rtp=True))

    def test_checker_detects_a_noncausal_feature(self):
        self.assertTrue(leaks(noncausal_features, with_rtp=False))

    def test_direction_variants_are_causal(self):
        for variant in ("down", "up", "both"):
            fn = lambda pk, with_rtp, v=variant: Q.add_context(Q.second_features(pk, 0.0, N_SEC, with_rtp, variant=v))
            self.assertFalse(leaks(fn, with_rtp=False), variant)


class DirectionVariants(unittest.TestCase):
    def test_variants_split_packets_by_direction(self):
        rng = np.random.default_rng(1)
        pk = make_packets(rng, 0, N_SEC, rate=50)
        d = Q.second_features(pk, 0.0, N_SEC, variant="down")
        u = Q.second_features(pk, 0.0, N_SEC, variant="up")
        b = Q.second_features(pk, 0.0, N_SEC, variant="both")
        self.assertEqual(d["pkts"].sum(), pk["down"].sum())
        self.assertEqual(u["pkts"].sum(), (~pk["down"]).sum())
        self.assertEqual(b["up_pkts"].sum(), (~pk["down"]).sum())
        self.assertNotIn("up_bytes", d.columns)
        self.assertIn("up_down_pkt_ratio", b.columns)

    def test_identify_client_prefers_more_peers(self):
        # client C talks to relay R (most packets) and to two other servers; R only talks to C
        src = pd.Series(["C", "R"] * 50 + ["C", "S1", "C", "S2"])
        dst = pd.Series(["R", "C"] * 50 + ["S1", "C", "S2", "C"])
        info = Q.identify_client(src, dst)
        self.assertEqual(info["client_ip"], "C")
        self.assertFalse(info["client_flag_tie"])

    def test_shift_labels(self):
        f = np.arange(5, dtype=float)
        self.assertTrue(np.allclose(Q.shift_labels(f, 2)[:3], [2, 3, 4]))
        self.assertTrue(np.isnan(Q.shift_labels(f, 2)[3:]).all())


class EventTargets(unittest.TestCase):
    def tearDown(self):
        Q.set_protocol(window="corrected")

    def test_target_window_matches_matching_rule_v1(self):
        # --window v1: y[s]=1 iff an onset t satisfies s+h <= t <= s+L
        Q.set_protocol(window="v1")
        n, onsets, h, L = 40, np.array([20]), 3, 10
        y = Q.make_targets(n, onsets, h, L)
        self.assertEqual(list(np.flatnonzero(y)), list(range(10, 18)))

    def test_target_window_matches_matching_rule_exact(self):
        # --window exact: y[s]=1 iff an onset is at t = s + h + 1
        Q.set_protocol(window="exact")
        n, onsets, h = 40, np.array([20]), 3
        self.assertEqual(list(np.flatnonzero(Q.make_targets(n, onsets, h, 10))), [16])

    def test_target_window_matches_matching_rule_corrected(self):
        # protocol v2 default: y[s]=1 iff an onset satisfies s + h + 1 <= t <= s + 11
        n, onsets, h = 40, np.array([20]), 3
        self.assertEqual(list(np.flatnonzero(Q.make_targets(n, onsets, h, 10))), list(range(9, 17)))


if __name__ == "__main__":
    unittest.main()
