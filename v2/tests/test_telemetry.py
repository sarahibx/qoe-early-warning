"""Privileged receiver-telemetry baseline (PROTOCOL_V2.md section 6): row s may use received-fps labels up to
s - TELEMETRY_DELAY_S only, and the RTP setting is open to 05_cv_eval.py alone."""
import argparse
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import qoe_common as Q  # noqa: E402


class TelemetryFeatures(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(7)
        self.fps = 25 + rng.normal(0, 1, 120)
        self.fps[[20, 21, 55]] = np.nan          # missing label seconds
        self.fps[60:66] = 8.0                    # a degradation episode

    def test_causal_with_delay(self):
        """Changing fps from second t on leaves every row s < t + delay unchanged, for several t and delays."""
        for delay in (1, 2):
            T = Q.telemetry_features(self.fps, delay)
            for t in (15, 40, 58, 61, 100):
                g = self.fps.copy()
                g[t:] = np.random.default_rng(t).uniform(0, 60, len(g) - t)
                T2 = Q.telemetry_features(g, delay)
                np.testing.assert_array_equal(T[: t + delay], T2[: t + delay], err_msg=f"delay {delay}, t {t}")
                self.assertFalse(np.array_equal(T[t + delay:], T2[t + delay:]), "later rows should see the change")

    def test_values_on_a_known_series(self):
        fps = np.arange(1.0, 31.0)               # fps[i] = i + 1
        T = Q.telemetry_features(fps, 1)
        s = 20                                    # latest visible label: fps[19] = 20
        x, lag4 = T[s, 0], T[s, 4]
        self.assertEqual(x, 20.0)
        self.assertEqual(lag4, 16.0)
        self.assertEqual(T[s, 5], np.median(np.arange(10.0, 20.0)))      # fps[9..18] = 10..19
        self.assertAlmostEqual(T[s, 6], 20.0 / 14.5)
        self.assertAlmostEqual(T[s, 10], 1.0)                            # (20 - 16) / 4
        self.assertEqual(T[s, 11], 0.0)                                  # nothing missing in the last 5

    def test_missing_and_startup_become_zero(self):
        T = Q.telemetry_features(self.fps, 1)
        self.assertTrue(np.isfinite(T).all())
        np.testing.assert_array_equal(T[0], 0.0)                         # nothing visible at row 0
        self.assertGreater(T[22, 11], 0)                                  # rows after the missing seconds count them
        self.assertEqual(T.shape, (len(self.fps), 12))


class RtpSettingGuard(unittest.TestCase):
    def parse(self, args):
        ap = Q.add_protocol_args(argparse.ArgumentParser())
        return ap.parse_args(args)

    def tearDown(self):
        Q.set_protocol(setting="ipudp")

    def test_scripts_without_allow_rtp_still_refuse(self):
        with self.assertRaises(SystemExit):
            Q.protocol_from_args(self.parse(["--setting", "rtp"]))

    def test_allow_rtp_opens_the_setting(self):
        self.assertEqual(Q.protocol_from_args(self.parse(["--setting", "rtp"]), allow_rtp=True)["setting"], "rtp")

    def test_only_05_allows_rtp(self):
        root = Path(__file__).resolve().parent.parent
        allowing = sorted(p.name for p in root.glob("[0-9][0-9]_*.py") if "allow_rtp=True" in p.read_text("utf-8"))
        self.assertEqual(allowing, ["05_cv_eval.py"])


if __name__ == "__main__":
    unittest.main()
