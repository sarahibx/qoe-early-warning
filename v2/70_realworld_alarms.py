"""U6b of docs/FINAL_EXPERIMENTS_PROTOCOL.md (Round 4): how often the alarms fire on the vcaml real-world captures.

Descriptive only: the captures (median 18 s) are too short for the onset rule, so alarms are not classified as false
or true and no onset is scored. Meet and Teams captures with a video frame-rate label; the label grid gives the row
alignment and length; IP/UDP features by the in-lab pipeline code. Models: the 25 fold models per application of the
score store (draws 0-4 x folds 0-4; refitted, stored validation and test scores reproduced, asserted), each with its
fa10 threshold (h = 1). Alarms per monitored hour (seconds >= 10, 5 s cooldown) and the share of captures with >= 1
alarm, mean over the 25 models; 95% CI by cluster bootstrap over the archive's capture folders (B = 2000, seed 12345).
In-lab reference at the same thresholds: alarms per monitored hour on the test calls, full length and the first N s
(N = real-world median label length: Meet 18, Teams 23); profile-level bootstrap.

Usage (from v2/): python 70_realworld_alarms.py --manifest <real-world manifest.csv>
Outputs: <cache>_realworld_<app>.pkl (features, not in git); results/final/u6b_realworld_alarms.csv (+ meta)
"""
import argparse
import pickle
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q

s42, cv = F.s42, F.cv
APPS = {"meet": 18, "teams": 23}


def feats(args):
    cid, net_csv, label_path, cols = args
    try:
        lab = Q.load_labels(label_path, "received_dt")
    except Exception:
        return cid, None
    pk, pm = Q.load_packets(net_csv, None, hashed_client=True)
    n = len(lab)
    t0 = float(lab["t"].iloc[0]) if (lab["t"].notna().all() and pm["time_is_epoch"]) else float(pk["time"].min())
    return cid, Q.add_context(Q.second_features(pk, t0, n, variant="down"))[cols].to_numpy(float)


def real_world(app, man, cols, workers):
    path = Path(f"{F.CACHE}_realworld_{app}.pkl")
    if path.exists():
        return pickle.loads(path.read_bytes())
    m = man[man.app == app]
    jobs = [(r.call_id, r.net_csv, r.label_path, cols) for r in m.itertuples()]
    with ProcessPoolExecutor(workers) as ex:
        X = {c: x for c, x in ex.map(feats, jobs, chunksize=8) if x is not None}
    folder = {r.call_id: Path(r.net_csv).parent.name for r in m.itertuples()}
    out = dict(X=X, folder={c: folder[c] for c in X})
    path.write_bytes(pickle.dumps(out))
    return out


def cluster_weights(groups, B=F.B):
    u = sorted(set(groups))
    R = np.random.default_rng(F.cv.BOOT_SEED).integers(0, len(u), (B, len(u)))
    Wg = np.stack([np.bincount(r, minlength=len(u)) for r in R]).astype(float)
    pos = {g: i for i, g in enumerate(u)}
    return Wg[:, [pos[g] for g in groups]], len(u)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    t0 = time.time()
    man = Q.read_manifest(a.manifest)
    rows = []
    for app, N in APPS.items():
        Q.set_protocol(label="received", window="corrected", wmax=10, setting="ipudp")
        base, _, cids, cols = s42.load_app(app, "ipudp", F.CACHE)
        RW = real_world(app, man, cols, a.workers)
        rw = sorted(RW["X"])
        Xrw = np.concatenate([RW["X"][c] for c in rw])
        cut_rw = np.cumsum([len(RW["X"][c]) for c in rw])[:-1]
        hrs_rw = np.array([Q.monitored(len(RW["X"][c])).sum() / 3600 for c in rw])
        Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], 1, Q.LEAD_MAX_S) for c in cids}
        al_rw, any_rw = [], []                            # per model: alarms per capture, >= 1 alarm per capture
        lab_full, lab_cut = {c: [] for c in cids}, {c: [] for c in cids}
        for r in F.DRAWS:
            store = F.load_store(app, draw=r)
            for k, fk in store["folds"].items():
                tr, vt = fk["tr"], fk["va"] + fk["te"]
                m = s42.rf().fit(np.concatenate([base[c]["X"][base[c]["v"]] for c in tr]),
                                 np.concatenate([Y[c][base[c]["v"]] for c in tr]))
                cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
                sc = dict(zip(vt, np.split(m.predict_proba(np.concatenate([base[c]["X"] for c in vt]))[:, 1], cuts)))
                assert all(np.array_equal(sc[c].astype(np.float32), fk["scores"][("random_forest", 1)][c])
                           for c in vt), f"{app} draw {r} fold {k}: refit differs from the score store"
                thr = fk["thr"][("random_forest", 1)]["fa10"]
                srw = np.split(m.predict_proba(Xrw)[:, 1], cut_rw)
                n_al = np.array([len(Q.alarm_list(s, thr)) for s in srw], float)
                al_rw.append(n_al)
                any_rw.append((n_al > 0).astype(float))
                for c in fk["te"]:
                    s = fk["scores"][("random_forest", 1)][c]
                    lab_full[c].append(len(Q.alarm_list(s, thr)))
                    lab_cut[c].append(len(Q.alarm_list(s[:N], thr)))
            print(f"  {app} draw {r} done ({time.time() - t0:.0f} s)", flush=True)
        A = np.mean(al_rw, axis=0)                       # mean alarms per capture over the 25 models
        Any = np.mean(any_rw, axis=0)
        Wc, n_folders = cluster_weights([RW["folder"][c] for c in rw])
        with np.errstate(all="ignore"):
            rate_bs, any_bs = (Wc @ A) / (Wc @ hrs_rw), (Wc @ Any) / Wc.sum(1)
        rate = float(A.sum() / hrs_rw.sum())
        row = dict(app=app, captures=len(rw), folders=n_folders, monitored_hours=float(hrs_rw.sum()),
                   realworld_alarms_per_hour=rate, realworld_lo=F.ci(rate_bs)[0], realworld_hi=F.ci(rate_bs)[1],
                   realworld_share_captures_with_alarm=float(Any.mean()), share_lo=F.ci(any_bs)[0],
                   share_hi=F.ci(any_bs)[1])
        ids = sorted(cids)
        W = F.weights(len(ids))
        for name, L, NN in (("inlab_full", lab_full, None), (f"inlab_first_{N}s", lab_cut, N)):
            al = np.array([np.mean(L[c]) for c in ids], float)
            h = np.array([Q.monitored(base[c]["n"] if NN is None else min(base[c]["n"], NN)).sum() / 3600
                          for c in ids])
            with np.errstate(all="ignore"):
                bs = (W @ al) / (W @ h)
            row.update({f"{name}_alarms_per_hour": float(al.sum() / h.sum()), f"{name}_lo": F.ci(bs)[0],
                        f"{name}_hi": F.ci(bs)[1], f"{name}_monitored_hours": float(h.sum())})
        rows.append(row)
    T = pd.DataFrame(rows)
    T.to_csv(F.OUT / "u6b_realworld_alarms.csv", index=False)
    F.write_meta(F.OUT / "u6b_realworld_alarms_meta.json", "U6b", t0, dict(
        models_per_app=25, rule="fa10", horizon=1, note="descriptive alarm rate; alarms not classified as false"))
    pd.set_option("display.width", 250)
    print(T.round(3).T.to_string())


if __name__ == "__main__":
    main()
