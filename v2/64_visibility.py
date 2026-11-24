"""U1 of docs/FINAL_EXPERIMENTS_PROTOCOL.md (Round 4): how much warning survives operator-realistic visibility?

Views of the downlink (direction from the full capture; labels, masks and onsets unchanged):
  sample10 / sample100  random packet sampling, each packet kept with probability 1/N (numpy generator seeded with
                        [4000 + N, CRC-32 of the call id]); the 32 IP/UDP features recomputed, counts not rescaled
  flow                  per-flow counters: pkts, bytes, bytes/pkts, silent + rel10/m3/m5/std5/slope5 of pkts and bytes
  ts1ms / ts10ms        capture timestamps truncated to 1 ms / 10 ms (floor); the 32 features recomputed
The full view rebuilt by this code must equal the cached features (asserted per call). Random forest with fixed
settings, score-store folds (asserted), h = 1, fa10; paired difference view - full visibility.

Usage (from v2/): python 64_visibility.py --build ; python 64_visibility.py --draw 0 ; python 64_visibility.py --combine
Outputs: <cache>_views_<app>.pkl (features, not in git); results/final/u1/draw<r>.pkl; --combine: u1_visibility.csv
"""
import argparse
import pickle
import time
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q

s42, cv = F.s42, F.cv
OUT = F.OUT / "u1"
APPS = ("meet", "teams")
VIEWS = ("sample10", "sample100", "flow", "ts1ms", "ts10ms")
FLOW = ["pkts", "bytes", "len_mean", "silent"] + [f"{c}_{t}" for c in ("pkts", "bytes")
                                                   for t in ("rel10", "m3", "m5", "std5", "slope5")]


def features(pk, t0, n, cols):
    return Q.add_context(Q.second_features(pk, t0, n, variant="down"))[cols].to_numpy(float)


def build_one(args):
    cid, net_csv, label_path, cols, ref = args
    lab = Q.load_labels(label_path, "received_dt")
    pk, pm = Q.load_packets(net_csv, None, hashed_client=True)
    n = len(lab)
    t0 = float(lab["t"].iloc[0]) if (lab["t"].notna().all() and pm["time_is_epoch"]) else float(pk["time"].min())
    full = Q.add_context(Q.second_features(pk, t0, n, variant="down"))
    assert np.array_equal(full[cols].to_numpy(float), ref), f"{cid}: rebuilt full view differs from the cache"
    out = {"flow": full[FLOW].to_numpy(float)}
    crc = zlib.crc32(cid.encode())
    for N in (10, 100):
        keep = np.random.default_rng([4000 + N, crc]).random(len(pk)) < 1.0 / N
        out[f"sample{N}"] = features(pk[keep], t0, n, cols)
    for name, q in (("ts1ms", 0.001), ("ts10ms", 0.01)):
        out[name] = features(pk.assign(time=np.floor(pk["time"].to_numpy() / q) * q), t0, n, cols)
    return cid, out


def build(a):
    t0 = time.time()
    man = Q.read_manifest("../manifest.csv").set_index("call_id")
    for app in APPS:
        Q.set_protocol(label="received", window="corrected", wmax=10, setting="ipudp")
        base, _, cids, cols = s42.load_app(app, "ipudp", F.CACHE)
        jobs = [(c, man.at[c, "net_csv"], man.at[c, "label_path"], cols, base[c]["X"]) for c in cids]
        with ProcessPoolExecutor(a.workers) as ex:
            V = dict(ex.map(build_one, jobs, chunksize=4))
        Path(f"{F.CACHE}_views_{app}.pkl").write_bytes(pickle.dumps(V))
        print(f"{app}: {len(V)} calls, full view identical to the cache ({time.time() - t0:.0f} s)", flush=True)


def run(a):
    t0 = time.time()
    out = {}
    for app in APPS:
        base, cids = F.load_base(app)
        V = pickle.loads(Path(f"{F.CACHE}_views_{app}.pkl").read_bytes())
        store = F.load_store(app, draw=a.draw)
        Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], 1, Q.LEAD_MAX_S) for c in cids}
        parts = {v: {} for v in VIEWS}
        for k, fk in store["folds"].items():
            te, va, tr = fk["te"], fk["va"], fk["tr"]
            vt = va + te
            cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
            ytr = np.concatenate([Y[c][base[c]["v"]] for c in tr])
            for v in VIEWS:
                m = s42.rf().fit(np.concatenate([V[c][v][base[c]["v"]] for c in tr]), ytr)
                sc = dict(zip(vt, np.split(m.predict_proba(np.concatenate([V[c][v] for c in vt]))[:, 1], cuts)))
                thr = s42.thresholds(sc, base, va, 1)[0]["fa10"]
                for c in te:
                    parts[v][c] = Q.score_call(Q.alarm_list(sc[c], thr), base[c]["on"], base[c]["v"], 1)
            print(f"  {app} draw {a.draw} fold {k + 1}/{cv.K} ({time.time() - t0:.0f} s)", flush=True)
        out[app] = parts
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"draw{a.draw}.pkl", "wb") as fh:
        pickle.dump(out, fh)
    F.write_meta(OUT / f"draw{a.draw}_meta.json", "U1", t0, dict(draw=a.draw, views=VIEWS, flow_features=FLOW,
                                                                  sampling_seed="[4000 + N, crc32(call id)]"))
    print(f"saved draw {a.draw} ({time.time() - t0:.0f} s)", flush=True)


def combine(a):
    t0 = time.time()
    D = [pickle.load(open(OUT / f"draw{r}.pkl", "rb")) for r in F.DRAWS]
    rows = []
    for app in APPS:
        base, ids = F.load_base(app)
        ids = sorted(ids)
        W = F.weights(len(ids))
        R = {"full": F.five_draw([F.parts_for(F.load_store(app, draw=r), base, "random_forest", 1, "fa10")
                                  for r in F.DRAWS], ids, W)}
        for v in VIEWS:
            R[v] = F.five_draw([d[app][v] for d in D], ids, W)
        for v, x in R.items():
            row = dict(app=app, view=v, features=len(FLOW) if v == "flow" else 32)
            for k in ("share_ge3", "recall", "fa_per_hour", "precision"):
                lo, hi = F.ci(x[k][2])
                row.update({k: x[k][0], f"{k}_lo": lo, f"{k}_hi": hi})
            if v != "full":
                for k in ("share_ge3", "recall"):
                    lo, hi = F.ci(x[k][2] - R["full"][k][2])
                    row.update({f"{k}_minus_full": x[k][0] - R["full"][k][0], f"{k}_minus_full_lo": lo,
                                f"{k}_minus_full_hi": hi})
            rows.append(row)
    T = pd.DataFrame(rows)
    T.to_csv(F.OUT / "u1_visibility.csv", index=False)
    F.write_meta(F.OUT / "u1_visibility_meta.json", "U1 combine", t0)
    for _, r in T.iterrows():
        d = "" if r["view"] == "full" else (f"  diff {100 * r.share_ge3_minus_full:+.1f} [{100 * r.share_ge3_minus_full_lo:+.1f},"
                                          f" {100 * r.share_ge3_minus_full_hi:+.1f}]")
        print(f"{r.app:6s} {r["view"]:10s} share {100 * r.share_ge3:5.1f} [{100 * r.share_ge3_lo:4.1f}, "
              f"{100 * r.share_ge3_hi:4.1f}]  recall {100 * r.recall:5.1f}  FA/h {r.fa_per_hour:5.1f}{d}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--draw", type=int, default=0)
    ap.add_argument("--combine", action="store_true")
    a = ap.parse_args()
    build(a) if a.build else combine(a) if a.combine else run(a)


if __name__ == "__main__":
    main()
