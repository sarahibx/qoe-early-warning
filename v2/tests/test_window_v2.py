"""Protocol v2 horizon rules on a synthetic call with an onset at label second t.

corrected (default): an alarm on row s is credited at horizon h if s + h + 1 <= t <= s + wmax + 1 (wmax 10);
exact (--window exact): only t = s + h + 1; v1 (--window v1): s + h <= t <= s + 10. One-to-one matching (earliest
unused alarm per onset) and the 5 s cooldown in every case; delivered warning = t - s - 1 - 0.083 s.

Run: python -m unittest discover -s tests -v
"""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import qoe_common as Q  # noqa: E402

N, T = 60, 30                     # call length, onset second
VALID = Q.monitored(N)            # no degraded or unlabelled second: every unmatched alarm is false
P = Q.PROCESSING_S


def score(rows, onsets, h):
    return Q.score_call(np.array(rows, int), np.array(onsets, int), VALID, h)


class Protocol(unittest.TestCase):
    window = "corrected"

    def setUp(self):
        Q.set_protocol(window=self.window, wmax=10)

    def tearDown(self):
        Q.set_protocol(window="corrected", wmax=10)


class CorrectedWindow(Protocol):
    def test_default_is_corrected(self):
        import argparse
        a = Q.add_protocol_args(argparse.ArgumentParser()).parse_args([])
        self.assertEqual((a.window, a.wmax), ("corrected", 10))

    def test_rows_t_minus_h_minus_1_and_t_minus_11_are_credited(self):
        for h in (1, 3, 5):
            for row in (T - h - 1, T - 11):
                r = score([row], [T], h)
                self.assertEqual((r["warned"], r["false_alarms"]), (1, 0), (h, row))
                self.assertAlmostEqual(r["delivered_warning_s"][0], T - row - 1 - P)
            r = score([T - h - 1], [T], h)
            self.assertAlmostEqual(r["delivered_warning_s"][0], h - P)
            self.assertAlmostEqual(score([T - 11], [T], h)["delivered_warning_s"][0], 10 - P)

    def test_row_t_minus_h_is_too_late(self):
        for h in (1, 3, 5):
            r = score([T - h], [T], h)
            self.assertEqual((r["warned"], r["false_alarms"]), (0, 1), h)

    def test_row_t_minus_12_is_too_early(self):
        for h in (1, 3, 5):
            r = score([T - 12], [T], h)
            self.assertEqual((r["warned"], r["false_alarms"]), (0, 1), h)

    def test_one_alarm_cannot_be_credited_to_two_onsets(self):
        # onsets at T and T+3: the alarm on row T-h-1 lies in both windows but credits only the first
        for h in (1, 3, 5):
            r = score([T - h - 1], [T, T + 3], h)
            self.assertEqual((r["events"], r["warned"], r["hit_alarms"], r["false_alarms"]), (2, 1, 1, 0), h)
            self.assertEqual(r["onset_leads"], [h + 1, None])
            # two alarms, both in both windows: each onset gets its own (earliest unused first)
            r = score([T - 9, T - h - 1], [T, T + 3], h)
            self.assertEqual((r["warned"], r["onset_leads"]), (2, [9, h + 4]), h)

    def test_cooldown_kept(self):
        flags = np.zeros(N)
        flags[[T - 6, T - 4, T - 2]] = 1.0
        self.assertEqual(list(Q.alarm_list(flags, 0.5)), [T - 6])

    def test_training_target_uses_the_same_rule(self):
        for h in (1, 3, 5):
            self.assertEqual(list(np.flatnonzero(Q.make_targets(N, [T], h, Q.LEAD_MAX_S))),
                             list(range(T - 11, T - h)))

    def test_wmax_sets_the_upper_limit(self):
        Q.set_protocol(wmax=5)
        for h in (1, 3, 5):
            self.assertEqual(score([T - 6], [T], h)["warned"], 1)
            self.assertEqual(score([T - 7], [T], h)["warned"], 0)
            self.assertEqual(list(np.flatnonzero(Q.make_targets(N, [T], h))), list(range(T - 6, T - h)))

    def test_delivered_shares(self):
        r = score([T - 5], [T], 1)                        # w = 4: delivered 3.917 s
        self.assertEqual((r["warned_dw3"], r["warned_dw5"]), (1, 0))
        r = score([T - 4], [T], 1)                        # w = 3: delivered 2.917 s < 3
        self.assertEqual((r["warned_dw3"], r["warned_dw5"]), (0, 0))


class ExactWindow(Protocol):
    window = "exact"

    def test_alarm_on_row_t_minus_h_minus_1_is_credited(self):
        for h in (1, 3, 5):
            r = score([T - h - 1], [T], h)
            self.assertEqual((r["warned"], r["false_alarms"]), (1, 0), h)
            self.assertEqual(r["leads"], [h + 1])
            self.assertAlmostEqual(r["delivered_warning_s"][0], h - P)

    def test_alarms_on_rows_t_minus_h_and_t_minus_h_minus_2_are_not(self):
        for h in (1, 3, 5):
            for row in (T - h, T - h - 2):
                r = score([row], [T], h)
                self.assertEqual((r["warned"], r["false_alarms"]), (0, 1), (h, row))

    def test_one_alarm_cannot_be_credited_to_two_onsets(self):
        for h in (1, 3, 5):
            r = score([T - h - 1], [T, T + 1], h)
            self.assertEqual((r["events"], r["warned"], r["hit_alarms"]), (2, 1, 1), h)

    def test_training_target_uses_the_same_rule(self):
        for h in (1, 3, 5):
            self.assertEqual(list(np.flatnonzero(Q.make_targets(N, [T], h))), [T - h - 1])


class V1Window(Protocol):
    window = "v1"

    def test_window_v1_flag_keeps_the_old_rule(self):
        self.assertEqual(score([T - 1], [T], 1)["warned"], 1)          # v1: s + h <= t <= s + 10
        self.assertEqual(score([T - 10], [T], 1)["warned"], 1)
        self.assertEqual(score([T - 11], [T], 1)["warned"], 0)
        self.assertAlmostEqual(score([T - 1], [T], 1)["delivered_warning_s"][0], -P)   # 0 s of warning
        self.assertEqual(list(np.flatnonzero(Q.make_targets(N, [T], 1, 10))), list(range(T - 10, T)))


if __name__ == "__main__":
    unittest.main()
