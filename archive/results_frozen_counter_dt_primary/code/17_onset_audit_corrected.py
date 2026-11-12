"""Onset audit per in-lab app: original framesPerSecond labels, superseded mean-spacing counter labels, and the
current real-spacing counter labels at shifts 0/1/2 (and the calibrated shift).

Usage: python 17_onset_audit_corrected.py --manifest manifest.csv --cache <dir>
"""
import argparse
import json
from pathlib import Path

import pandas as pd

import qoe_common as Q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    p = Path(a.out) / "calibration.json"
    cal = json.loads(p.read_text())["label_shift_s"] if p.exists() else {}
    man = Q.read_manifest(a.manifest)
    man = man[man.dataset == "in_lab"].reset_index(drop=True)
    rows = []
    for app in ("meet", "teams", "webex"):
        m = man[man.app == app]
        for label, variant, labels, shifts in (
                ("framesPerSecond series (original)", "combined", "series", [0]),
                ("counter / mean spacing (superseded)", "down", "counter", [0]),
                ("counter / real spacing (current)", "down", "counter_dt", sorted({0, 1, 2, cal.get(app, 1)}))):
            calls, fails = Q.load_all(m, a.cache, variant=variant, labels=labels)
            for S in shifts:
                ons = [len(Q.detect_events(Q.shift_labels(c.fps, S))[0]) for c in calls]
                secs = sum(len(c.fps) for c in calls)
                rows.append(dict(app=app, labels=label, label_shift_s=S, calls=len(calls), hours=round(secs / 3600, 2),
                                 onsets=sum(ons), calls_with_onset=sum(o > 0 for o in ons),
                                 onsets_per_hour=round(sum(ons) / (secs / 3600), 2)))
    df = pd.DataFrame(rows)
    df.to_csv(Path(a.out) / "onset_audit_corrected.csv", index=False)
    print(df.to_string(index=False))


if __name__ == "__main__":
    main()
