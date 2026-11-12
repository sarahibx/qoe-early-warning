"""Scoring rules: one-to-one matching, duplicate-alarm variants, recovery-based degraded mask."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import qoe_common as Q  # noqa: E402


def sc(fired, onsets, h=1, n=60):
    return Q.score_call(np.array(fired, int), np.array(onsets, int), np.ones(n, bool), h)


class OneToOne(unittest.TestCase):
    def test_one_alarm_cannot_credit_two_onsets(self):
        # alarm at 5 lies in the window of onsets 9 and 12; only one may be credited
        r = sc([5], [9, 12])
        self.assertEqual((r["warned"], r["alarms"], r["hit_alarms"]), (1, 1, 1))

    def test_two_alarms_credit_two_onsets_in_time_order(self):
        r = sc([5, 11], [9, 18])
        self.assertEqual(r["warned"], 2)
        self.assertEqual(sorted(r["leads"]), [4, 7])

    def test_duplicate_alarm_is_counted_and_separable(self):
        # alarms at 2 and 8, one onset at 12: first credits it, second is a duplicate in its window
        r = sc([2, 8], [12])
        self.assertEqual((r["warned"], r["alarms"], r["dup_alarms"]), (1, 2, 1))
        a = Q.aggregate([r])
        self.assertEqual(a["false_alarms"], 1)            # variant b: duplicate counts as false
        self.assertEqual(a["false_alarms_ignoredup"], 0)  # variant a: duplicate ignored

    def test_alarm_outside_every_window_is_false_not_duplicate(self):
        r = sc([30], [12])
        self.assertEqual((r["warned"], r["dup_alarms"]), (0, 0))
        self.assertEqual(Q.aggregate([r])["false_alarms_ignoredup"], 1)

    def test_horizon_excludes_too_late_alarms(self):
        self.assertEqual(sc([11], [12], h=3)["warned"], 0)   # only 1 s ahead, needs >= 3
        self.assertEqual(sc([9], [12], h=3)["warned"], 1)    # exactly 3 s ahead


class DegradedMask(unittest.TestCase):
    def setUp(self):
        self.fps = np.array([30.0] * 20 + [10, 10, 10] + [20, 20, 26, 30, 30])

    def test_onset_found(self):
        on, en, _, bases = Q.detect_events_ext(self.fps)
        self.assertEqual((list(on), list(en)), ([20], [22]))
        self.assertEqual(bases[20], 30.0)

    def test_old_mask_ends_with_detected_run_new_mask_waits_for_recovery(self):
        on, en, _, bases = Q.detect_events_ext(self.fps)
        old = Q.valid_mask(self.fps, on, en)
        new = Q.valid_mask_recover(self.fps, on, en, bases)
        self.assertFalse(old[20:23].any())
        self.assertTrue(old[23:25].all())            # 20 fps seconds still valid under the old rule
        self.assertFalse(new[20:25].any())           # still below 0.8 x 30 = 24
        self.assertTrue(new[25])                     # 26 fps > 24: recovered


if __name__ == "__main__":
    unittest.main()
