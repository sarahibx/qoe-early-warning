"""IP/UDP setting uses no RTP field: for one real call per app, deleting every rtp.* column from the packet CSV
must leave the features (all variants), the labels and the identified client unchanged.

Needs the real data: uses manifest.csv in the project folder (or $QOE_MANIFEST); skipped if it is missing.
Run: python -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import qoe_common as Q  # noqa: E402

MANIFEST = Path(os.environ.get("QOE_MANIFEST", ROOT.parent / "manifest.csv"))   # the shared project manifest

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

VARIANTS = ("down", "up", "both")


def one_call_per_app():
    man = Q.read_manifest(MANIFEST)
    man = man[man.dataset == "in_lab"].sort_values("call_id")
    return [man[man.app == app].iloc[0] for app in ("meet", "teams", "webex")]


@unittest.skipUnless(_data_available(MANIFEST), f"real data not available ({MANIFEST})")
class NoRtpFields(unittest.TestCase):
    def test_dropping_rtp_columns_changes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            for row in one_call_per_app():
                with self.subTest(app=row.app, call=row.call_id):
                    raw = pd.read_csv(row.net_csv)
                    rtp = [c for c in raw.columns if c.lower().startswith("rtp.")]
                    self.assertTrue(rtp, "the CSV has no rtp.* columns, so the test would prove nothing")
                    stripped = Path(tmp) / f"{row.app}_nortp.csv"
                    raw.drop(columns=rtp).to_csv(stripped, index=False)
                    row2 = row.copy()
                    row2["net_csv"] = str(stripped)
                    a = Q.build_calls(row, False, VARIANTS)
                    b = Q.build_calls(row2, False, VARIANTS)
                    for v in VARIANTS:
                        pd.testing.assert_frame_equal(a[v].X, b[v].X, check_exact=True, obj=f"{v} features")
                        np.testing.assert_array_equal(a[v].fps, b[v].fps)
                        self.assertEqual(a[v].meta["client_ip"], b[v].meta["client_ip"])
                        self.assertFalse(any(c.startswith("rtp") for c in a[v].X.columns))


if __name__ == "__main__":
    unittest.main()
