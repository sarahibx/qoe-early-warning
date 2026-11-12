"""Processing time p per feature row: feature extraction plus model inference, as an online observer would run it.

For each second s of a call, the features of row s are computed from the downlink packets of the last few seconds
only (window [t0 + max(0, s-12), t0+s+1): enough for the 11-row lookback of add_context), then one prediction is
made. The row is checked against the row the pipeline computes for the whole call (the cached features), so the
timed code is the real feature code. Model: the pipeline's random forest (200 trees, min_samples_leaf 5,
balanced_subsample) at h = 1, trained on the app's other calls; inference is timed with the pipeline setting
(n_jobs=-1) and single-threaded (n_jobs=1). Packet loading is not timed (an online observer already has the
packets). Timer: time.perf_counter.

Outputs (results/audit/): processing_time_rows.csv, processing_time_summary.csv, processing_time_meta.json.
Usage: python 25_processing_time.py --manifest manifest.csv --cache <dir> [--calls-per-app 5]
"""
import argparse
import copy
import json
import os
import platform
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

import cv_helpers as H
import qoe_common as Q

WIN = 12        # rows before s kept in the window (lookback is 10 rows for *_rel10, plus margin)


def machine():
    info = dict(platform=platform.platform(), python=platform.python_version(), logical_cpus=os.cpu_count(),
                processor=platform.processor())
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        info["cpu"] = winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
    except Exception:
        pass
    try:
        import ctypes

        class MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = MS()
        m.dwLength = ctypes.sizeof(MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        info["ram_gb"] = round(m.ullTotalPhys / 2 ** 30, 1)
    except Exception:
        pass
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="manifest.csv")
    ap.add_argument("--cache", required=True)
    ap.add_argument("--calls-per-app", type=int, default=5)
    ap.add_argument("--out", default="results/audit")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    man = Q.read_manifest(a.manifest).set_index("call_id")
    rows = []
    for app in ("meet", "teams", "webex"):
        base, cols, Y, _ = H.load_base(a.manifest, [app], a.cache, variant="down", shift=1)
        ids = sorted(c for c in base if base[c]["n"] >= 30)
        timed = ids[:a.calls_per_app]
        tr = [c for c in base if c not in timed]
        rf = RandomForestClassifier(n_estimators=200, min_samples_leaf=5, class_weight="balanced_subsample",
                                    n_jobs=-1, random_state=0)
        rf.fit(np.concatenate([base[c]["X"][base[c]["v"]] for c in tr]),
               np.concatenate([Y[1][c][base[c]["v"]] for c in tr]))
        rf1 = copy.deepcopy(rf)
        rf1.n_jobs = 1
        for cid in timed:
            r = man.loc[cid]
            lab = Q.load_labels(r.label_path, Q.CORRECTED_LABELS)
            t0, n = float(lab["t"].iloc[0]), len(lab)
            pk, _ = Q.load_packets(r.net_csv, hashed_client=True)
            tt = pk["time"].to_numpy()
            Xfull = base[cid]["X"]
            for s in range(Q.PRIMARY.startup, n):
                a0 = time.perf_counter()
                w0 = max(0, s - WIN)
                lo, hi = np.searchsorted(tt, t0 + w0, "left"), np.searchsorted(tt, t0 + s + 1, "left")
                F = Q.second_features(pk.iloc[lo:hi], t0 + w0, s - w0 + 1, variant="down")
                x = Q.add_context(F)[cols].to_numpy(float)[-1:]
                a1 = time.perf_counter()
                p = rf.predict_proba(x)[0, 1]
                a2 = time.perf_counter()
                p1 = rf1.predict_proba(x)[0, 1]
                a3 = time.perf_counter()
                rows.append(dict(app=app, call_id=cid, s=s, feature_ms=1e3 * (a1 - a0), infer_ms=1e3 * (a2 - a1),
                                 infer_1thread_ms=1e3 * (a3 - a2), total_ms=1e3 * (a2 - a0),
                                 total_1thread_ms=1e3 * ((a1 - a0) + (a3 - a2)),
                                 max_abs_diff_vs_pipeline=float(np.max(np.abs(x[0] - Xfull[s]))), same_score=bool(p == p1)))
            print(f"{app} {cid[-36:]}: {n - Q.PRIMARY.startup} rows", flush=True)
    R = pd.DataFrame(rows)
    R.to_csv(out / "processing_time_rows.csv", index=False)
    summ = []
    for app, g in list(R.groupby("app")) + [("all", R)]:
        d = dict(app=app, calls=g.call_id.nunique(), rows=len(g),
                 rows_identical_to_pipeline=int((g.max_abs_diff_vs_pipeline <= 1e-9).sum()),
                 max_abs_diff_vs_pipeline=float(g.max_abs_diff_vs_pipeline.max()))
        for col in ("feature_ms", "infer_ms", "total_ms", "infer_1thread_ms", "total_1thread_ms"):
            d[f"{col}_median"], d[f"{col}_p99"], d[f"{col}_max"] = g[col].median(), g[col].quantile(0.99), g[col].max()
        summ.append(d)
    S = pd.DataFrame(summ)
    S.to_csv(out / "processing_time_summary.csv", index=False)
    (out / "processing_time_meta.json").write_text(json.dumps(Q.provenance(dict(
        args=vars(a), machine=machine(), window_rows=WIN + 1, timer="time.perf_counter",
        model="RandomForestClassifier(200, min_samples_leaf=5, balanced_subsample, random_state=0), h=1",
        not_timed="packet loading from CSV")), indent=2, default=str))
    pd.set_option("display.width", 250)
    print(json.dumps(machine()))
    print(S.round(2).T.to_string())


if __name__ == "__main__":
    main()
