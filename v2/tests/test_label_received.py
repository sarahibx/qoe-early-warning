"""Received-frame label (E11): fps = delta framesReceived / real sample spacing on the same video track as the
decoded label, on the same 1 Hz grid with the same missing-sample rules.

Needs the real data (the project manifest or $QOE_MANIFEST); skipped otherwise.
Run: python -m unittest discover -s tests -v
"""
import json
import os
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import qoe_common as Q  # noqa: E402

MANIFEST = Path(os.environ.get("QOE_MANIFEST", ROOT.parent / "manifest.csv"))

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



@unittest.skipUnless(_data_available(MANIFEST), f"real data not available ({MANIFEST})")
class ReceivedLabel(unittest.TestCase):
    def test_same_grid_counter_and_missing_rule(self):
        man = Q.read_manifest(MANIFEST)
        man = man[man.dataset == "in_lab"].sort_values("call_id")
        for app in ("meet", "teams", "webex"):
            row = man[man.app == app].iloc[0]
            with self.subTest(app=app, call=row.call_id):
                rec = Q.load_labels(row.label_path, "received_dt")
                dec = Q.load_labels(row.label_path, "counter_dt")
                np.testing.assert_array_equal(rec["t"].to_numpy(), dec["t"].to_numpy())       # same grid
                # same missing-sample rule: a second without a stats sample is missing in both labels
                self.assertTrue((np.isnan(rec["fps"]) == np.isnan(dec["fps"])).mean() > 0.95)
                # close to the decoded label (a correlation is meaningless on a steady call: +-1 frame jitter only)
                m = ~(np.isnan(rec["fps"]) | np.isnan(dec["fps"]))
                self.assertLessEqual(np.median(np.abs(rec["fps"][m] - dec["fps"][m])), 2.0)
                # the received label really reads framesReceived: total frames match the counter's increase
                d = json.loads(Path(row.label_path).read_text())
                st = next(pc["stats"] for pc in d["PeerConnections"].values()
                          if any(k.endswith("-framesReceived") for k in pc.get("stats", {})))
                tracks = [k[:-len("-framesReceived")] for k in st if k.endswith("-framesReceived")]
                totals = {tr: np.nanmax(Q._vals(st[tr + "-framesReceived"]["values"])) -
                              np.nanmin(Q._vals(st[tr + "-framesReceived"]["values"])) for tr in tracks}
                self.assertTrue(any(abs(np.nansum(rec["fps"]) - tot) / max(tot, 1) < 0.15 for tot in totals.values()))


if __name__ == "__main__":
    unittest.main()
