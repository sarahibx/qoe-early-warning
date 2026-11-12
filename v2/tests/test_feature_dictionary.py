"""Feature dictionary (E10) covers every feature column exactly once, and only the RFC 3550 feature is named
jitter or delay.

Run: python -m unittest discover -s tests -v
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import feature_dictionary as FD  # noqa: E402
import qoe_common as Q  # noqa: E402
import rtp_features as RF  # noqa: E402
from test_rtp_features import synthetic_call  # noqa: E402


class Dictionary(unittest.TestCase):
    def test_every_column_has_exactly_one_row(self):
        pk, t0, n = synthetic_call()
        cols = set()
        for v in ("down", "both", "combined", "up"):
            cols |= set(Q.add_context(Q.second_features(pk, t0, n, variant=v)).columns)
        dn = RF.downlink_rtp(pk)
        cols |= set(RF.rtp_context(RF.rtp_second_features(dn, t0, n, RF.select_streams(dn))).columns)
        names = FD.names()
        self.assertEqual(len(names), len(set(names)), "duplicate rows")
        self.assertEqual(set(names), cols)

    def test_only_the_rfc3550_feature_says_jitter_or_delay(self):
        bad = [c for c in FD.names() if re.search("jitter|delay", c) and not c.startswith("rtp_jitter_rfc3550")]
        self.assertEqual(bad, [])

    def test_markdown_written(self):
        p = ROOT / "FEATURE_DICTIONARY.md"
        if p.exists():
            rows = [l for l in p.read_text(encoding="utf-8").splitlines() if l.startswith("| ") and not l.startswith("| setting")]
            self.assertEqual(len(rows), len(FD.rows()), "FEATURE_DICTIONARY.md is stale: run feature_dictionary.py")


if __name__ == "__main__":
    unittest.main()
