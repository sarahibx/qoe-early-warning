"""Group-level bootstrap (E5): impairment-profile groups are resampled; with one call per group it is exactly the
call-level bootstrap; calls of one group always enter a resample together.

Run: python -m unittest discover -s tests -v
"""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cv_helpers as H  # noqa: E402

cv = H.cv


class GroupBootstrap(unittest.TestCase):
    def test_singleton_groups_equal_the_call_bootstrap(self):
        n, B = 37, 200
        W = cv.boot_weights([f"g{i}" for i in range(n)], B)
        idx = cv.boot_idx(n, B)
        Wc = np.stack([np.bincount(r, minlength=n) for r in idx]).astype(float)
        np.testing.assert_array_equal(W, Wc)

    def test_calls_of_one_group_move_together(self):
        groups = ["a", "a", "b", "c", "c", "c", "d"]
        W = cv.boot_weights(groups, 500)
        np.testing.assert_array_equal(W[:, 0], W[:, 1])
        np.testing.assert_array_equal(W[:, 3], W[:, 5])
        self.assertTrue(np.all(W.reshape(500, -1)[:, [0, 2, 3, 6]].sum(1) == 4))   # 4 groups drawn per resample

    def test_boot_point_estimate_unchanged(self):
        parts = [dict(events=1, warned=w, alarms=a, hit_alarms=w, false_alarms=a - w, deg_alarms=0, dup_alarms=0,
                      leads=[2] * w, hours=0.1, hours_all=0.11) for w, a in ((1, 2), (0, 3), (1, 1), (0, 0))]
        b1 = cv.boot(parts, 100)
        b2 = cv.boot(parts, 100, groups=["x", "y", "z", "w"])
        self.assertEqual(b1["f1"], b2["f1"])
        self.assertEqual((b1["f1_lo"], b1["f1_hi"]), (b2["f1_lo"], b2["f1_hi"]))


if __name__ == "__main__":
    unittest.main()
