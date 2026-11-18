"""U5 of docs/FINAL_EXPERIMENTS_PROTOCOL.md (Round 4): processing cost per call-second on one core.

The process is pinned to one logical CPU, every numerical library is limited to one thread, and random-forest
inference runs with n_jobs = 1. Model: the primary random forest (IP/UDP, h = 1) trained on the application's other
calls. Timed calls: the first 20 call ids (sorted) per application with >= 30 s.
  (i)  streaming: for each second s >= 10, the features of row s from the downlink packets of the last 12 s, then one
       prediction (as 25_processing_time.py); the row must equal the cached feature row (checked);
  (ii) batched: the features of each whole call, then one prediction call over all rows of all timed calls.
Per-call-second cost in ms (median and 99th percentile for streaming; total / rows for batched) and concurrent calls
per core = 1000 / cost. Packet capture and CSV parsing are not timed.

Usage (from v2/): python 68_processing_cost.py   -> results/final/u5_processing_cost.csv (+ _meta.json)
"""
import os

for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[v] = "1"

import copy  # noqa: E402
import importlib.util  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import final_common as F  # noqa: E402
import qoe_common as Q  # noqa: E402

_spec = importlib.util.spec_from_file_location("p25", Path(__file__).with_name("25_processing_time.py"))
p25 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(p25)
WIN, N_CALLS = 12, 20


def pin_one_core():
    if sys.platform == "win32":
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
        k.SetProcessAffinityMask.restype = ctypes.c_int
        return bool(k.SetProcessAffinityMask(k.GetCurrentProcess(), 1))
    os.sched_setaffinity(0, {0})
    return True


def main():
    pinned = pin_one_core()
    t_start = time.time()
    man = Q.read_manifest("../manifest.csv").set_index("call_id")
    rows, batch = [], []
    for app in ("meet", "teams"):
        Q.set_protocol(label="received", window="corrected", wmax=10, setting="ipudp")
        base, _, cids, cols = F.s42.load_app(app, "ipudp", F.CACHE)
        timed = sorted(c for c in cids if base[c]["n"] >= 30)[:N_CALLS]
        tr = [c for c in cids if c not in timed]
        Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], 1, Q.LEAD_MAX_S) for c in tr}
        rf = F.s42.rf().fit(np.concatenate([base[c]["X"][base[c]["v"]] for c in tr]),
                            np.concatenate([Y[c][base[c]["v"]] for c in tr]))
        rf1 = copy.deepcopy(rf)
        rf1.n_jobs = 1
        feat_s, n_rows, Xs = 0.0, 0, []
        for cid in timed:
            r = man.loc[cid]
            lab = Q.load_labels(r.label_path, "received_dt")
            pk, pm = Q.load_packets(r.net_csv, None, hashed_client=True)
            n = len(lab)
            t0 = float(lab["t"].iloc[0]) if (lab["t"].notna().all() and pm["time_is_epoch"]) else float(pk["time"].min())
            tt = pk["time"].to_numpy()
            for s in range(Q.PRIMARY.startup, n):                       # (i) streaming
                a0 = time.perf_counter()
                w0 = max(0, s - WIN)
                lo, hi = np.searchsorted(tt, t0 + w0, "left"), np.searchsorted(tt, t0 + s + 1, "left")
                x = Q.add_context(Q.second_features(pk.iloc[lo:hi], t0 + w0, s - w0 + 1, variant="down"))[cols]
                x = x.to_numpy(float)[-1:]
                a1 = time.perf_counter()
                rf1.predict_proba(x)
                a2 = time.perf_counter()
                rows.append(dict(app=app, call_id=cid, s=s, feature_ms=1e3 * (a1 - a0), infer_ms=1e3 * (a2 - a1),
                                 total_ms=1e3 * (a2 - a0),
                                 max_abs_diff_vs_pipeline=float(np.max(np.abs(x[0] - base[cid]["X"][s])))))
            b0 = time.perf_counter()                                     # (ii) batched
            X = Q.add_context(Q.second_features(pk, t0, n, variant="down"))[cols].to_numpy(float)
            feat_s += time.perf_counter() - b0
            n_rows += n
            Xs.append(X)
        b1 = time.perf_counter()
        rf1.predict_proba(np.concatenate(Xs))
        infer_s = time.perf_counter() - b1
        batch.append(dict(app=app, calls=len(timed), rows=n_rows, feature_ms_per_row=1e3 * feat_s / n_rows,
                          infer_ms_per_row=1e3 * infer_s / n_rows, total_ms_per_row=1e3 * (feat_s + infer_s) / n_rows))
        print(f"{app}: {len(timed)} calls timed", flush=True)
    R, B = pd.DataFrame(rows), pd.DataFrame(batch)
    out = []
    for app, g in list(R.groupby("app")) + [("all", R)]:
        b = B if app == "all" else B[B.app == app]
        tot_b = float((b.total_ms_per_row * b.rows).sum() / b.rows.sum())
        out.append(dict(app=app, calls=g.call_id.nunique(), rows=len(g),
                        rows_identical_to_pipeline=int((g.max_abs_diff_vs_pipeline <= 1e-9).sum()),
                        max_abs_diff_vs_pipeline=float(g.max_abs_diff_vs_pipeline.max()),
                        streaming_feature_ms_median=g.feature_ms.median(), streaming_infer_ms_median=g.infer_ms.median(),
                        streaming_ms_median=g.total_ms.median(), streaming_ms_p99=g.total_ms.quantile(0.99),
                        streaming_calls_per_core_median=1000 / g.total_ms.median(),
                        streaming_calls_per_core_p99=1000 / g.total_ms.quantile(0.99),
                        batched_ms_per_call_second=tot_b, batched_calls_per_core=1000 / tot_b))
    T = pd.DataFrame(out)
    T.to_csv(F.OUT / "u5_processing_cost.csv", index=False)
    mach = p25.machine()
    F.write_meta(F.OUT / "u5_processing_cost_meta.json", "U5", t_start, dict(
        machine=mach, pinned_to_one_cpu=pinned, threads=1, window_rows=WIN + 1, timer="time.perf_counter",
        batched=B.to_dict("records"), not_timed="packet capture and CSV parsing"))
    print(mach)
    print(T.round(2).T.to_string())


if __name__ == "__main__":
    main()
