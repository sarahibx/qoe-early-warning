"""The task's rules on hand-made cases (no data needed)."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qoe_bench import scoring as S  # noqa: E402


def truth(n=60, on=(30,), masked=()):
    v = np.ones(n, bool)
    v[:S.STARTUP_S] = False
    for a, b in masked:
        v[a:b + 1] = False
    return dict(n=n, on=np.array(on, int), v=v)


class Matching(unittest.TestCase):
    def test_hit_with_three_seconds_warning(self):
        d = truth()
        p = S.score_call(np.array([25]), d["on"], d["v"], 1)        # window for t = 30, h = 1: rows 19..28
        self.assertEqual((p["warned"], p["false_alarms"], p["warned_dw3"]), (1, 0, 1))
        self.assertAlmostEqual(p["delivered_warning_s"][0], 30 - 25 - 1 - S.PROCESSING_S)

    def test_late_warning_is_not_credited(self):
        d = truth()
        p = S.score_call(np.array([29]), d["on"], d["v"], 1)        # 0.9 s before the onset second: too late
        self.assertEqual((p["warned"], p["false_alarms"]), (0, 1))

    def test_early_alarm_outside_the_window(self):
        d = truth()
        p = S.score_call(np.array([18]), d["on"], d["v"], 1)        # 11 s before: beyond the 10 s window
        self.assertEqual((p["warned"], p["false_alarms"]), (0, 1))

    def test_false_alarm_without_onset(self):
        d = truth(on=())
        p = S.score_call(np.array([15]), d["on"], d["v"], 1)
        self.assertEqual((p["events"], p["false_alarms"]), (0, 1))

    def test_two_alarms_for_one_onset(self):
        d = truth()
        p = S.score_call(np.array([20, 26]), d["on"], d["v"], 1)    # one-to-one: the earliest credits the onset
        self.assertEqual((p["warned"], p["false_alarms"]), (1, 1))
        self.assertAlmostEqual(p["delivered_warning_s"][0], 30 - 20 - 1 - S.PROCESSING_S)

    def test_alarm_during_an_episode_is_not_false(self):
        d = truth(masked=[(30, 35)])
        p = S.score_call(np.array([32]), d["on"], d["v"], 1)
        self.assertEqual((p["warned"], p["false_alarms"], p["alarms"]), (0, 0, 1))

    def test_longer_horizon_shrinks_the_window(self):
        d = truth()
        self.assertEqual(S.score_call(np.array([27]), d["on"], d["v"], 3)["warned"], 0)   # rows 19..26 at h = 3
        self.assertEqual(S.score_call(np.array([26]), d["on"], d["v"], 3)["warned"], 1)


class AlarmPolicy(unittest.TestCase):
    def test_cooldown_and_startup(self):
        s = np.zeros(40)
        s[[5, 15, 16, 17, 21, 22]] = 1.0
        np.testing.assert_array_equal(S.alarms(s, 0.5), [15, 21])   # 5: startup; 16, 17: cooldown; 22: after 21

    def test_alarm_at_threshold(self):
        s = np.zeros(20)
        s[12] = 0.7
        np.testing.assert_array_equal(S.alarms(s, 0.7), [12])


class OnsetRule(unittest.TestCase):
    def test_two_second_drop_is_an_onset(self):
        fps = np.r_[np.full(25, 30.0), [15, 15], np.full(10, 30.0)]
        on, en, _ = S.onsets_of(fps)
        np.testing.assert_array_equal(on, [25])
        np.testing.assert_array_equal(en, [26])

    def test_one_second_dip_and_mild_drop_are_not(self):
        fps = np.r_[np.full(25, 30.0), [15], np.full(5, 30.0), [19, 19, 19], np.full(5, 30.0)]
        self.assertEqual(len(S.onsets_of(fps)[0]), 0)               # 19 > 0.6 x 30

    def test_low_baseline_gives_no_onset(self):
        fps = np.r_[np.full(25, 8.0), [2, 2, 2], np.full(5, 8.0)]
        self.assertEqual(len(S.onsets_of(fps)[0]), 0)

    def test_episode_masks_until_recovery(self):
        fps = np.r_[np.full(25, 30.0), [10, 10, 20, 22, 25], np.full(5, 30.0)]
        d = S.call_truth(fps)
        self.assertEqual(list(np.flatnonzero(~d["v"][S.STARTUP_S:]) + S.STARTUP_S), [25, 26, 27, 28])  # 25 > 24


class Threshold(unittest.TestCase):
    def test_unreachable_budget_gives_no_threshold(self):
        d = truth(on=())
        s = np.r_[np.zeros(10), np.ones(50)]                        # every scored second alarms
        self.assertIsNone(S.threshold([s], [d], 1, 2))


if __name__ == "__main__":
    unittest.main()
