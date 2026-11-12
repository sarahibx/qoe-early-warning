"""Old (unstable time sort) vs rebuilt (stable sort) downlink IP/UDP caches: per label mode, calls compared,
calls exactly equal, columns that differ and the largest absolute difference; labels and onsets compared.
Usage (from v2/): python scratch/compare_caches.py <cache base>   -> scratch/cache_rebuild_check.json
"""
import json
import pickle
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, ".")
import qoe_common as Q  # noqa: E402

base = sys.argv[1]
out = {}
for name, new in (("received", f"{base}_down_recv"), ("decoded", f"{base}_down")):
    old = Path(new + "_presort")
    new = Path(new)
    files = sorted(p.name for p in old.glob("*.pkl"))
    same, cols, mx, lab, on, missing = 0, set(), 0.0, 0, 0, 0
    for f in files:
        if not (new / f).exists():
            missing += 1
            continue
        a, b = pickle.loads((old / f).read_bytes()), pickle.loads((new / f).read_bytes())
        if a.X.equals(b.X) and np.array_equal(a.fps, b.fps, equal_nan=True):
            same += 1
            continue
        d = np.abs(a.X.to_numpy(float) - b.X[a.X.columns].to_numpy(float))
        cols |= set(a.X.columns[(d > 0).any(0)])
        mx = max(mx, float(np.nanmax(d)))
        lab += not np.array_equal(a.fps, b.fps, equal_nan=True)
        on += len(Q.detect_events_ext(Q.shift_labels(a.fps, 1))[0]) != len(Q.detect_events_ext(Q.shift_labels(b.fps, 1))[0])
    out[name] = dict(calls=len(files), exactly_equal=same, differ=len(files) - same - missing, missing_in_new=missing,
                     columns_differing=sorted(cols), max_abs_diff=mx, labels_differ=lab, onset_counts_differ=on,
                     new_files=len(list(new.glob("*.pkl"))))
Path("scratch/cache_rebuild_check.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=1))
