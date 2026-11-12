"""Feature-family ablation (PROTOCOL_V2.md section 9, run 3): which feature families carry the warning signal, in
the IP/UDP and the RTP setting, for Meet and Teams.

Same calls (RTP-eligible), folds (seed 2000 + draw), random forest, validation-chosen thresholds and label-free alarm
policy as the main grid (05_cv_eval.py); the full model therefore reproduces the main-grid random forest of that draw,
which is checked against results/main/..._parts.pkl and stored in the meta file. Horizon h = 1 (as the primary
endpoint). Per feature family:
  * drop: the random forest retrained without the family (threshold re-chosen on validation);
  * perm: the full model, with the family's columns permuted jointly across the test rows (validation scores and the
    threshold untouched).
In the RTP setting the RTP block is split into four families (frames, loss/order, jitter, other), and "drop:all RTP"
retrains on the IP/UDP columns only (it should equal the IP/UDP full model; --combine reports whether it does).
Metrics per rule (fa10 = primary, valF1): share of onsets warned >= 3 s (primary), recall, F1, FA/h. Bootstrap
arrays use the call-level resamples of the main grid (calls sorted by id, B = 1000, seed 12345), so the loss
full - variant is paired, and the five-draw combine (--combine) averages per-draw arrays as 29_combine_settings.py.

Usage (from v2/):
  python 33_ablation.py --manifest ../manifest.csv --cache <dir> --app meet --setting ipudp --draw 0
  python 33_ablation.py --combine [--draws 5]
Outputs: results/ablation/ablation_<app>_<setting>_draw<r>.pkl (+ _meta.json); --combine: results/ablation/ablation.csv
"""
import argparse
import json
import pickle
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

import cv_helpers as H
import qoe_common as Q

warnings.filterwarnings("ignore")
cv = H.cv
OUT = Path("results/ablation")
RULES = ("fa10", "valF1")
METRICS = ("share_ge3", "recall", "f1", "fa_per_hour")


def family(col):
    if col.startswith("rtp_"):
        if col.startswith(("rtp_frames", "rtp_frame_")):
            return "RTP frames"
        if col.startswith(("rtp_lost", "rtp_out_of_order", "rtp_duplicates", "rtp_restarts")):
            return "RTP loss/order"
        if col.startswith("rtp_jitter"):
            return "RTP jitter"
        return "RTP other"
    if col.startswith("len_"):
        return "packet size"
    if col.startswith("iat_"):
        return "inter-arrival"
    if col.startswith("bursts"):
        return "bursts"
    if col.startswith(("pkts", "bytes")) or col == "silent":
        return "rate"
    raise ValueError(f"no family for {col}")


def rf():
    return RandomForestClassifier(n_estimators=200, min_samples_leaf=5, class_weight="balanced_subsample",
                                  n_jobs=-1, random_state=0)


def build(manifest, cache, app, setting):
    Q.set_protocol(label="received", window="corrected", setting=setting)
    man = Q.read_manifest(manifest)
    man = man[(man.app == app) & (man.dataset == "in_lab")].reset_index(drop=True)
    calls, _ = Q.load_all(man, cache, variant="down", setting=setting)
    el = pd.read_csv(Path(__file__).with_name("results") / "rtp" / "rtp_calls.csv")
    ok = set(el.loc[el["eligible"].astype(str) == "True", "call_id"])
    calls = [c for c in calls if c.call_id in ok]
    key_of = {r["call_id"]: cv.group_key(r, "profile") for _, r in man.iterrows()}
    cols = list(calls[0].X.columns) if setting == "rtp" else [c for c in calls[0].X.columns if not c.startswith("rtp_")]
    base, ge = {}, {}
    for c in calls:
        assert list(c.X.columns if setting == "rtp" else [x for x in c.X.columns if not x.startswith("rtp_")]) == cols
        fps = Q.shift_labels(c.fps, 1)
        on, en, _, bs = Q.detect_events_ext(fps)
        base[c.call_id] = dict(X=c.X[cols].to_numpy(float), v=Q.valid_mask_recover(fps, on, en, bs), on=on,
                               n=len(c.fps), key=key_of[c.call_id])
        ge[key_of[c.call_id]] = ge.get(key_of[c.call_id], 0) + len(on)
    return [c.call_id for c in calls], base, ge, cols


def per_call_arrays(parts_of, cids_sorted):
    P = [parts_of[c] for c in cids_sorted]
    return dict(ev=np.array([p["events"] for p in P], float), tp=np.array([p["warned"] for p in P], float),
                dw3=np.array([p["warned_dw3"] for p in P], float), fp=np.array([Q.false_alarms(p) for p in P], float),
                hr=np.array([p["hours"] for p in P], float))


def metrics(A, W):
    """Point estimate (W = ones) or bootstrap arrays (W = resample weights) of METRICS."""
    EV, TP, D3, FP, HR = (W @ A[k] for k in ("ev", "tp", "dw3", "fp", "hr"))
    with np.errstate(all="ignore"):
        return dict(share_ge3=D3 / EV, recall=TP / EV, f1=2 * TP / (2 * TP + FP + (EV - TP)), fa_per_hour=FP / HR)


def run(a):
    cids, base, ge, cols = build(a.manifest, a.cache, a.app, a.setting)
    fams = {}
    for j, c in enumerate(cols):
        fams.setdefault(family(c), []).append(j)
    drops = dict(fams)
    if a.setting == "rtp":
        drops["all RTP"] = [j for j, c in enumerate(cols) if c.startswith("rtp_")]
    print({f: len(j) for f, j in fams.items()}, flush=True)
    h = 1
    Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], h, Q.LEAD_MAX_S) for c in cids}
    rng = np.random.default_rng(2000 + a.draw)
    folds = cv.make_folds(ge, rng, cv.K)
    k_of = {g: i for i, f in enumerate(folds) for g in f}
    fold_of = {c: k_of[base[c]["key"]] for c in cids}
    prng = np.random.default_rng(7 + a.draw)
    variants = ["full"] + [f"drop:{f}" for f in drops] + [f"perm:{f}" for f in fams]
    parts = {(v, r): {} for v in variants for r in RULES}

    def add(v, sc, va, te):
        thr = H.fold_thresholds(sc, base, va, h, rules=RULES)
        for r in RULES:
            for c in te:
                parts[(v, r)][c] = Q.score_call(Q.alarm_list(sc[c], thr[r]), base[c]["on"], base[c]["v"], h)

    for k in range(cv.K):
        te = [c for c in cids if fold_of[c] == k]
        va = [c for c in cids if fold_of[c] == (k + 1) % cv.K]
        tr = [c for c in cids if fold_of[c] not in (k, (k + 1) % cv.K)]
        Xtr = np.concatenate([base[c]["X"][base[c]["v"]] for c in tr])
        ytr = np.concatenate([Y[c][base[c]["v"]] for c in tr])
        vt = va + te
        Xvt = np.concatenate([base[c]["X"] for c in vt])
        cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
        nva = sum(base[c]["n"] for c in va)
        m = rf().fit(Xtr, ytr)
        p_full = m.predict_proba(Xvt)[:, 1]
        add("full", dict(zip(vt, np.split(p_full, cuts))), va, te)
        for f, jj in fams.items():
            Xp = Xvt.copy()
            perm = nva + prng.permutation(len(Xvt) - nva)
            Xp[nva:, jj] = Xvt[perm][:, jj]
            pp = m.predict_proba(Xp)[:, 1]
            pp[:nva] = p_full[:nva]
            add(f"perm:{f}", dict(zip(vt, np.split(pp, cuts))), va, te)
        for f, jj in drops.items():
            keep = [j for j in range(len(cols)) if j not in set(jj)]
            md = rf().fit(Xtr[:, keep], ytr)
            add(f"drop:{f}", dict(zip(vt, np.split(md.predict_proba(Xvt[:, keep])[:, 1], cuts))), va, te)
        print(f"fold {k + 1}/{cv.K} done", flush=True)

    srt = sorted(cids)
    W = cv.boot_weights(srt, a.boot)
    one = np.ones((1, len(srt)))
    stats = {}
    for key, pc in parts.items():
        A = per_call_arrays(pc, srt)
        pt, bs = metrics(A, one), metrics(A, W)
        stats[key] = {mname: (float(pt[mname][0]), bs[mname]) for mname in METRICS}
        stats[key]["counts"] = dict(events=int(A["ev"].sum()), warned=int(A["tp"].sum()),
                                    warned_dw3=int(A["dw3"].sum()), false_alarms=int(A["fp"].sum()))
    # check: the full model reproduces the main-grid random forest of this draw (fa10, h = 1)
    tag = "rtp" if a.setting == "rtp" else "rtpcalls"
    ref = pickle.load(open(Path("results/main") / f"cv_in_lab_{a.app}_shift1_{tag}_draw{a.draw}_parts.pkl", "rb"))
    agg = Q.aggregate(ref["parts"]["fa10"][("random_forest", 1)])
    check = dict(ours=stats[("full", "fa10")]["counts"],
                 main_grid=dict(events=int(agg["events"]), warned=int(agg["warned"]),
                                false_alarms=int(agg["false_alarms"])))
    check["agrees"] = all(check["ours"][k] == check["main_grid"][k] for k in ("events", "warned", "false_alarms"))
    print("check against main grid:", check, flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    name = f"ablation_{a.app}_{a.setting}_draw{a.draw}"
    with open(OUT / f"{name}.pkl", "wb") as fh:
        pickle.dump(dict(stats=stats, families={f: [cols[j] for j in jj] for f, jj in drops.items()},
                         app=a.app, setting=a.setting, draw=a.draw, order=srt), fh)
    (OUT / f"{name}_meta.json").write_text(json.dumps(Q.provenance(dict(
        args=vars(a), check=check, n_calls=len(cids), n_features=len(cols),
        families={f: [cols[j] for j in jj] for f, jj in drops.items()}, fold_seed=2000 + a.draw,
        permutation_seed=7 + a.draw)), indent=2, default=str))
    for v in variants:
        s = stats[(v, "fa10")]
        print(f"{v:22s} share_ge3 {s['share_ge3'][0]:.3f}  recall {s['recall'][0]:.3f}  "
              f"FA/h {s['fa_per_hour'][0]:.1f}", flush=True)


def combine(a):
    rows = []
    for app in ("meet", "teams"):
        for setting in ("ipudp", "rtp"):
            fs = [OUT / f"ablation_{app}_{setting}_draw{r}.pkl" for r in range(a.draws)]
            if not all(f.exists() for f in fs):
                print(f"skip {app} {setting}: {sum(f.exists() for f in fs)}/{a.draws} draws")
                continue
            D = [pickle.load(open(f, "rb")) for f in fs]
            assert all(d["order"] == D[0]["order"] for d in D)
            for (v, r) in D[0]["stats"]:
                row = dict(app=app, setting=setting, variant=v, rule=r, draws=a.draws,
                           n_features_dropped=len(D[0]["families"].get(v.split(":", 1)[-1], [])) if v != "full" else 0)
                for mname in METRICS:
                    pts = np.array([d["stats"][(v, r)][mname][0] for d in D])
                    arr = np.nanmean(np.stack([d["stats"][(v, r)][mname][1] for d in D]), axis=0)
                    lo, hi = cv.ci(arr)
                    row.update({mname: pts.mean(), f"{mname}_min": pts.min(), f"{mname}_max": pts.max(),
                                f"{mname}_lo": lo, f"{mname}_hi": hi})
                    if v != "full":
                        dp = np.array([d["stats"][("full", r)][mname][0] - d["stats"][(v, r)][mname][0] for d in D])
                        da = np.nanmean(np.stack([d["stats"][("full", r)][mname][1] - d["stats"][(v, r)][mname][1]
                                                  for d in D]), axis=0)
                        lo, hi = cv.ci(da)
                        row.update({f"{mname}_loss": dp.mean(), f"{mname}_loss_lo": lo, f"{mname}_loss_hi": hi})
                rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "ablation.csv", index=False)
    for app in ("meet", "teams"):                  # rtp "drop:all RTP" vs ipudp "full", per draw (counts)
        for r in range(a.draws):
            fr, fi = OUT / f"ablation_{app}_rtp_draw{r}.pkl", OUT / f"ablation_{app}_ipudp_draw{r}.pkl"
            if fr.exists() and fi.exists():
                x = pickle.load(open(fr, "rb"))["stats"][("drop:all RTP", "fa10")]["counts"]
                y = pickle.load(open(fi, "rb"))["stats"][("full", "fa10")]["counts"]
                print(f"{app} draw {r}: rtp drop:all RTP == ipudp full: {x == y}")
    pd.set_option("display.width", 250)
    s = df[df.rule == "fa10"]
    print(s[["app", "setting", "variant", "share_ge3", "share_ge3_loss", "share_ge3_loss_lo", "share_ge3_loss_hi",
             "recall", "recall_loss", "recall_loss_lo", "recall_loss_hi", "fa_per_hour"]].round(3).to_string(index=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest")
    ap.add_argument("--cache")
    ap.add_argument("--app", default="meet", choices=["meet", "teams"])
    ap.add_argument("--setting", default="ipudp", choices=["ipudp", "rtp"])
    ap.add_argument("--draw", type=int, default=0)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--combine", action="store_true")
    ap.add_argument("--draws", type=int, default=5)
    a = ap.parse_args()
    if a.combine:
        combine(a)
    else:
        assert a.manifest and a.cache, "--manifest and --cache are required"
        run(a)


if __name__ == "__main__":
    main()
