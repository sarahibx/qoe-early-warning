"""Delivered-warning summary (05_cv_eval.delivered_rows) and the validation-calibrated random control
(vr_control) on synthetic calls.

Run: python -m unittest discover -s tests -v
"""
import json
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cv_helpers as H  # noqa: E402
import qoe_common as Q  # noqa: E402

cv = H.cv
N = 80


def part(rows, onsets, h=1):
    return Q.score_call(np.array(rows, int), np.array(onsets, int), Q.monitored(N), h)


class Delivered(unittest.TestCase):
    def setUp(self):
        Q.set_protocol(window="corrected", wmax=10)

    def test_shares_counts_and_distribution(self):
        # warnings w = t - s - 1: 1, 4, 6, none -> delivered 0.917, 3.917, 5.917
        pl = [part([28], [30]), part([25], [30]), part([23], [30]), part([], [30])]
        parts = {("valF1", "random_forest", 1): pl}
        r = cv.delivered_rows(parts, 50, ["a", "b", "c", "d"], list(parts))[0]
        self.assertEqual((r["onsets"], r["warned"], r["n_ge3"], r["n_ge5"]), (4, 3, 2, 1))
        self.assertAlmostEqual(r["share_ge3"], 0.5)
        self.assertEqual(json.loads(r["delivered_distribution"]), {"0.917": 1, "3.917": 1, "5.917": 1})
        self.assertEqual(r["n_zero_warning"], 0)

    def test_zero_warning_count_under_v1(self):
        Q.set_protocol(window="v1")
        try:
            pl = [part([29], [30]), part([27], [30])]           # w = 0 (credited only under v1) and w = 2
            r = cv.delivered_rows({("valF1", "m", 1): pl}, 20, ["a", "b"], [("valF1", "m", 1)])[0]
            self.assertEqual((r["warned"], r["n_zero_warning"]), (2, 1))
        finally:
            Q.set_protocol(window="corrected")

    def test_vr_control_and_paired_difference(self):
        rng = np.random.default_rng(0)
        base = {f"c{i}": dict(n=N, on=np.array([40]), v=Q.monitored(N)) for i in range(8)}
        scores = {c: rng.random(N) for c in base}
        va, te = ["c0", "c1", "c2", "c3"], ["c4", "c5", "c6", "c7"]
        avg, per_seed = cv.vr_control(scores, 0.9, va, te, base, 1, (0, 0, 1))
        self.assertEqual(len(per_seed), cv.N_RANDOM_SEEDS)
        mean_alarms = np.mean([sum(p["alarms"] for p in sp) for sp in per_seed])
        self.assertAlmostEqual(sum(avg[c]["alarms"] for c in te), mean_alarms)
        self.assertAlmostEqual(sum(sum(avg[c]["dw_hist"].values()) for c in te), sum(avg[c]["warned"] for c in te))
        model = [part([30], [40]) for _ in te]                     # w = 9: delivered 8.917 s
        parts = {("valF1", "random_forest", 1): model, ("valF1", "vr_random_forest", 1): [avg[c] for c in te]}
        rows = cv.delivered_rows(parts, 50, te, list(parts))
        r = rows[0]
        self.assertEqual(r["share_ge5"], 1.0)
        self.assertAlmostEqual(r["share_ge5_minus_vr"], 1.0 - rows[1]["share_ge5"])


if __name__ == "__main__":
    unittest.main()
