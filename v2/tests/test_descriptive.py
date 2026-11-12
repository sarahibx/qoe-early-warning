"""Report builders: an app-and-setting cell with fewer than 20 calls containing an onset is descriptive --
counts and point estimates only, no CI, no ranking.

Run: python -m unittest discover -s tests -v
"""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import qoe_common as Q  # noqa: E402


def load(name, fname):
    spec = importlib.util.spec_from_file_location(name, ROOT / fname)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Descriptive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.B = load("build07", "07_build_report.py")
        cls.T = load("tables06", "06_make_tables.py")
        cls.tmp = tempfile.TemporaryDirectory()
        R = Path(cls.tmp.name)
        for app, n in (("meet", 37), ("teams", 87), ("webex", 14)):
            (R / f"cv_in_lab_{app}_shift1_meta.json").write_text(json.dumps(dict(calls_with_onset=n)))
        cls.B.R, cls.B.CAL = R, {}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_rule(self):
        self.assertTrue(Q.is_descriptive(14))
        self.assertFalse(Q.is_descriptive(20))
        self.assertFalse(Q.is_descriptive(None))           # unknown: not flagged

    def test_07_strips_ci_and_ranking_for_webex_only(self):
        rows = [["meet", "random_forest", "0.40 [0.30, 0.50]", "+0.10 [+0.02, +0.18]"],
                ["webex", "random_forest", "0.20 [0.05, 0.35]", "+0.05 [-0.10, +0.20]"]]
        out = self.B.md(rows, ["app", "method", "F1", "F1 minus vr_"])
        lines = out.splitlines()
        self.assertIn("| meet | random_forest | 0.40 [0.30, 0.50] | +0.10 [+0.02, +0.18] |", lines)
        self.assertIn("| webex (descriptive) | random_forest | 0.20 | -- |", lines)
        self.assertIn("webex 14", out)

    def test_06_point_estimate_only(self):
        r = pd.Series(dict(f1=0.2, f1_lo=0.05, f1_hi=0.35))
        self.assertEqual(self.T.with_ci(r, "f1", desc=True), "0.20")
        self.assertEqual(self.T.with_ci(r, "f1"), "0.20 [0.05, 0.35]")
        self.assertTrue(self.T.descriptive(dict(calls_with_onset=14)))
        self.assertFalse(self.T.descriptive(dict(calls_with_onset=21)))


if __name__ == "__main__":
    unittest.main()
