"""Lead-time shares against rate-matched random alarms, and the split by impairment type.

Reproduces repeat 0 of 05_cv_eval.py exactly (same calls, folds, random scores, models, thresholds, one-to-one
scoring, recovery mask) and keeps what 05 does not save: the matched lead of every onset.

Alarms come from Q.alarm_list (label-free); the label mask is used only when scoring (Q.score_call).
1. Lead-time shares. For each method and threshold rule (valF1, fa5, fa10, fa20; every threshold chosen on the
   validation fold), the share of ALL onsets warned at least
   x = 1/2/3/5 s ahead (x = 1 is recall at h = 1). Next to it, random scores fired at the same number of alarms
   in each test fold (rate-matched, label-free; 05 does this for valF1 only, here also for fa20). Call-level
   bootstrap CIs (seed 12345, identical resamples for method and random, so the difference CI is paired).
2. Impairment-type split. Cells from the profile ids (fields read as throughput mean/spread f1/f2, latency
   mean/spread f3/f4, loss f5: inferred from correlations, the dataset does not document them; see
   12_decode_profiles.py) and from the observed shape of each onset. Profile cells are per call (tertiles of
   the app's calls), so FA/h is defined. Onset-shape cells are per onset (rules fixed before any result was seen):
     fps shape      step if fps stays > 0.85 x baseline in [t-5, t-1], gradual if it already dipped to <= 0.85 x.
                    Uses the label only, so it is not circular with respect to the traffic features.
     traffic shape  r = median downlink pkts/s in [t-3, t-1] / median in [t-13, t-4]; step if r >= 0.9, gradual
                    if r < 0.9. CIRCULAR: the models see these packets, so a lead advantage here is partly
                    built in.
   CIs only for cells with >= 10 onsets.
Outputs: results/lead_onsets.csv, lead_calls.csv, lead_shares.csv, impairment_split.csv, lead_impairment_meta.json.

Usage: python 20_lead_impairment.py --manifest manifest.csv --app meet --cache <dir> [--variant down] [--label-shift 1]
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import cv_helpers as H
import qoe_common as Q

cv = H.cv
RULES = ("valF1", "fa5", "fa10", "fa20")       # all thresholds chosen on the validation fold
METHODS = ["random", "traffic_change", "logreg", "random_forest", "hgb"]
LEADS = (1, 2, 3, 5)
MIN_CI = 10
FPS_DIP, PKT_DROP = 0.85, 0.9


def onset_shapes(fps, bs, pk, t):
    pre = fps[max(0, t - 5):t]
    fs = "unknown" if np.isnan(pre).all() else ("gradual" if np.nanmin(pre) <= FPS_DIP * bs[t] else "step")
    a, b = pk[max(0, t - 3):t], pk[max(0, t - 13):max(0, t - 3)]
    ts = "unknown" if len(a) == 0 or len(b) == 0 or np.median(b) <= 0 else \
        ("gradual" if np.median(a) / np.median(b) < PKT_DROP else "step")
    return fs, ts


def run(a):
    man = Q.read_manifest(a.manifest)
    man = man[(man.app == a.app) & (man.dataset == a.dataset)].reset_index(drop=True)
    calls, fails = Q.load_all(man, a.cache, with_rtp=False, variant=a.variant)
    key_of = {r["call_id"]: cv.group_key(r, "profile") for _, r in man.iterrows()}
    cols = [c for c in calls[0].X.columns if not c.startswith("rtp_")]
    base, ge = {}, {}
    for c in calls:
        fps = Q.shift_labels(c.fps, a.label_shift)
        on, en, _, bs = Q.detect_events_ext(fps)
        v = Q.valid_mask_recover(fps, on, en, bs)
        base[c.call_id] = dict(X=c.X[cols].to_numpy(float), v=v, on=on, n=len(c.fps), fps=fps, bs=bs,
                               pk=c.X["pkts"].to_numpy(float), br=c.X["bytes_rel10"].to_numpy(float),
                               key=key_of[c.call_id])
        ge[key_of[c.call_id]] = ge.get(key_of[c.call_id], 0) + len(on)
    cids = [c.call_id for c in calls]
    Y = {h: {c: Q.make_targets(base[c]["n"], base[c]["on"], h, Q.LEAD_MAX_S) for c in cids} for h in cv.HORIZONS}

    # ---- repeat r of 05_cv_eval.run_repeat (default 0), same RNG sequence
    rng = np.random.default_rng(2000 + getattr(a, "repeat", 0))
    folds = cv.make_folds(ge, rng, cv.K)
    k_of = {g: i for i, f in enumerate(folds) for g in f}
    fold_of = {c: k_of[base[c]["key"]] for c in cids}
    rsc = {c: rng.random(base[c]["n"]) for c in cids}
    tcs = {c: np.clip(1.0 - base[c]["br"], 0, 1) for c in cids}
    parts = {}                                   # (rule, method, h) -> {cid: score_call dict}
    oof = {}                                     # (method, h) -> {cid: test-fold scores}
    sel = getattr(a, "models", None)             # smoke runs: restrict learned models / horizons
    methods = [m for m in METHODS if m in ("random", "traffic_change") or not sel or m in sel]
    for k in range(cv.K):
        te = [c for c in cids if fold_of[c] == k]
        va = [c for c in cids if fold_of[c] == (k + 1) % cv.K]
        tr = [c for c in cids if fold_of[c] not in (k, (k + 1) % cv.K)]
        for h in (getattr(a, "horizons", None) or cv.HORIZONS):
            Xtr = np.concatenate([base[c]["X"][base[c]["v"]] for c in tr])
            ytr = np.concatenate([Y[h][c][base[c]["v"]] for c in tr])
            models = {
                "logreg": make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=2000)),
                "random_forest": RandomForestClassifier(n_estimators=200, min_samples_leaf=5,
                                                        class_weight="balanced_subsample", n_jobs=-1, random_state=0),
                "hgb": HistGradientBoostingClassifier(max_iter=150, learning_rate=0.1, class_weight="balanced",
                                                      early_stopping=False, random_state=0),
            }
            models = {k_: v_ for k_, v_ in models.items() if k_ in methods}
            vt = va + te
            Xall = np.concatenate([base[c]["X"] for c in vt])
            cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
            sc = {"random": rsc, "traffic_change": tcs}
            for name, m in models.items():
                m.fit(Xtr, ytr)
                sc[name] = dict(zip(vt, np.split(m.predict_proba(Xall)[:, 1], cuts)))
            for method in methods:
                for c in te:
                    oof.setdefault((method, h), {})[c] = sc[method][c]
                thr = H.fold_thresholds(sc[method], base, va, h, RULES)       # validation calls only
                for rule in RULES:
                    n_al = 0
                    for c in te:
                        d = base[c]
                        p = Q.score_call(Q.alarm_list(sc[method][c], thr[rule]), d["on"], d["v"], h)
                        parts.setdefault((rule, method, h), {})[c] = p
                        n_al += p["alarms"]
                    if method != "random":
                        tt = cv.rate_match_thr([rsc[c] for c in te], n_al)
                        for c in te:
                            d = base[c]
                            parts.setdefault((rule, f"rm_{method}", h), {})[c] = Q.score_call(
                                Q.alarm_list(rsc[c], tt), d["on"], d["v"], h)
        print(f"  {a.app}: fold {k + 1}/{cv.K} done", flush=True)
    return man, base, cids, parts, oof


def ci(x):
    return cv.ci(x)


def shares(cl, on_rows, B, seed_n=None):
    """Point + bootstrap shares >= x over the calls in `cl` (list of cids) with onsets `on_rows` (DataFrame with
    call_id, lead). Returns dict x -> (point, boot array)."""
    idx = cv.boot_idx(len(cl), B)
    pos = {c: i for i, c in enumerate(cl)}
    ev = np.zeros(len(cl))
    cnt = {x: np.zeros(len(cl)) for x in LEADS}
    for r in on_rows.itertuples():
        i = pos[r.call_id]
        ev[i] += 1
        for x in LEADS:
            if not np.isnan(r.lead) and r.lead >= x:
                cnt[x][i] += 1
    out = {}
    E = ev[idx].sum(1)
    for x in LEADS:
        with np.errstate(all="ignore"):
            out[x] = (cnt[x].sum() / ev.sum() if ev.sum() else np.nan, np.where(E > 0, cnt[x][idx].sum(1) / E, np.nan))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--app", required=True)
    ap.add_argument("--dataset", default="in_lab")
    ap.add_argument("--cache", required=True)
    ap.add_argument("--variant", choices=Q.VARIANTS, default="down")
    ap.add_argument("--label-shift", type=int, default=1)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--out", default="results")
    ap.add_argument("--draw", type=int, dest="repeat", default=0, help="fold draw r (folds seeded 2000 + r)")
    a = ap.parse_args()
    out = Path(a.out)
    man, base, cids, parts, _ = run(a)
    tag = f"{a.dataset}_{a.app}" + (f"_shift{a.label_shift}" if a.label_shift else "")

    # ---- check: valF1 aggregates must equal the 05 headline (repeat 0)
    hp = out / f"cv_{tag}_headline.csv"
    check = {}
    sfx = f"_draw{a.repeat}" if a.repeat else ""
    if hp.exists() and not a.repeat:
        hd = pd.read_csv(hp)
        for (rule, m, h), pc in parts.items():
            if rule != "valF1":
                continue
            row = hd[(hd.rule == rule) & (hd.method == m) & (hd.h == h)]
            if len(row):
                ag = Q.aggregate(list(pc.values()))
                check[f"{m}_h{h}"] = dict(f1_here=ag["f1"], f1_05=float(row.f1.iloc[0]),
                                          fa_here=ag["false_alarms"], fa_05=int(row.false_alarms.iloc[0]))
        bad = {k: v for k, v in check.items() if abs((v["f1_here"] or 0) - (v["f1_05"] or 0)) > 1e-9 or v["fa_here"] != v["fa_05"]}
        print(f"reproduction check vs {hp.name}: {len(check)} compared, {len(bad)} differ", bad if bad else "")

    # ---- per-onset and per-call tables
    prof = {}
    for c in cids:
        f = [int(x) for x in base[c]["key"].split("_")]
        prof[c] = dict(zip([f"f{i + 1}" for i in range(7)], f))
    shp = {}
    for c in cids:
        d = base[c]
        for t in d["on"]:
            shp[(c, int(t))] = onset_shapes(d["fps"], d["bs"], d["pk"], int(t))
    orows, crows = [], []
    for (rule, m, h), pc in parts.items():
        for c, p in pc.items():
            crows.append(dict(app=a.app, rule=rule, method=m, h=h, call_id=c, events=p["events"], warned=p["warned"],
                              alarms=p["alarms"], false_alarms=Q.false_alarms(p), deg_alarms=p.get("deg_alarms", 0),
                              hours=p["hours"], hours_all=p.get("hours_all", p["hours"]), **prof[c]))
            for t, L in zip(p["onsets"], p["onset_leads"]):
                fs, ts = shp[(c, t)]
                orows.append(dict(app=a.app, rule=rule, method=m, h=h, call_id=c, t=t,
                                  lead=np.nan if L is None else L, fps_shape=fs, traffic_shape=ts, **prof[c]))
    O, C = pd.DataFrame(orows), pd.DataFrame(crows)
    O.to_csv(out / f"lead_onsets_{a.app}{sfx}.csv", index=False)
    C.to_csv(out / f"lead_calls_{a.app}{sfx}.csv", index=False)

    # ---- 1. lead shares vs rate-matched random
    B = a.boot
    srows = []
    for (rule, m, h) in sorted(k for k in parts if not k[1].startswith("rm_") and k[1] != "random"):
        if h != 1:
            continue
        o_m = O[(O.rule == rule) & (O.method == m) & (O.h == h)]
        o_r = O[(O.rule == rule) & (O.method == f"rm_{m}") & (O.h == h)]
        c_m = C[(C.rule == rule) & (C.method == m) & (C.h == h)]
        c_r = C[(C.rule == rule) & (C.method == f"rm_{m}") & (C.h == h)]
        sm, sr = shares(cids, o_m, B), shares(cids, o_r, B)
        row = dict(app=a.app, rule=rule, method=m, h=h, onsets=len(o_m), alarms=int(c_m.alarms.sum()),
                   alarms_random=int(c_r.alarms.sum()), fa_per_hour=c_m.false_alarms.sum() / c_m.hours.sum(),
                   fa_per_hour_random=c_r.false_alarms.sum() / c_r.hours.sum(),
                   median_lead=float(o_m.lead.median()), median_lead_random=float(o_r.lead.median()))
        for x in LEADS:
            (pm, bm), (pr, br) = sm[x], sr[x]
            row.update({f"ge{x}": pm, f"ge{x}_lo": ci(bm)[0], f"ge{x}_hi": ci(bm)[1],
                        f"ge{x}_random": pr, f"ge{x}_random_lo": ci(br)[0], f"ge{x}_random_hi": ci(br)[1],
                        f"ge{x}_diff": pm - pr, f"ge{x}_diff_lo": ci(bm - br)[0], f"ge{x}_diff_hi": ci(bm - br)[1]})
        srows.append(row)
    S = pd.DataFrame(srows)
    S.to_csv(out / f"lead_shares_{a.app}{sfx}.csv", index=False)

    # ---- 2. impairment split
    cdf = pd.DataFrame([dict(call_id=c, **prof[c]) for c in cids])
    cdf["f2_over_f1"] = cdf.f2 / cdf.f1.where(cdf.f1 > 0)
    cells = [("all", "all", list(cids))]
    for col, name in (("f1", "throughput f1"), ("f2_over_f1", "throughput spread f2/f1"), ("f3", "latency f3")):
        q1, q2 = cdf[col].quantile([1 / 3, 2 / 3])
        cells += [(name, f"low (<= {q1:.3g})", cdf.call_id[cdf[col] <= q1].tolist()),
                  (name, "mid", cdf.call_id[(cdf[col] > q1) & (cdf[col] <= q2)].tolist()),
                  (name, f"high (> {q2:.3g})", cdf.call_id[cdf[col] > q2].tolist())]
    cells += [("loss f5", "0", cdf.call_id[cdf.f5 == 0].tolist()), ("loss f5", "> 0", cdf.call_id[cdf.f5 > 0].tolist())]
    irows = []
    for h in sorted({k[2] for k in parts}):
        for rule in RULES:
            for m in [x for x in ("random_forest", "hgb", "logreg", "traffic_change") if (rule, x, h) in parts]:
                om = O[(O.rule == rule) & (O.method == m) & (O.h == h)]
                orr = O[(O.rule == rule) & (O.method == f"rm_{m}") & (O.h == h)]
                cm = C[(C.rule == rule) & (C.method == m) & (C.h == h)].set_index("call_id")
                defs = [(fam, lev, cl, om[om.call_id.isin(cl)], orr[orr.call_id.isin(cl)], True) for fam, lev, cl in cells]
                for col in ("fps_shape", "traffic_shape"):
                    for lev in ("step", "gradual"):
                        sel_m, sel_r = om[om[col] == lev], orr[orr[col] == lev]
                        cl = sorted(set(sel_m.call_id))
                        defs.append((col.replace("_", " ") + (" (circular)" if col == "traffic_shape" else ""), lev, cl,
                                     sel_m, sel_r, False))
                for fam, lev, cl, sm_, sr_, per_call in defs:
                    n_on = len(sm_)
                    row = dict(app=a.app, h=h, rule=rule, method=m, family=fam, level=lev, calls=len(cl), onsets=n_on,
                               fa_per_hour=(cm.loc[cl].false_alarms.sum() / cm.loc[cl].hours.sum()) if per_call and cl else np.nan)
                    if n_on and cl:
                        pm, pr = shares(cl, sm_, B), shares(cl, sr_, B)
                        for x in LEADS:
                            row[f"ge{x}"], row[f"ge{x}_random"] = pm[x][0], pr[x][0]
                            if n_on >= MIN_CI:
                                row[f"ge{x}_lo"], row[f"ge{x}_hi"] = ci(pm[x][1])
                                row[f"ge{x}_diff_lo"], row[f"ge{x}_diff_hi"] = ci(pm[x][1] - pr[x][1])
                        row["median_lead"] = float(sm_.lead.median())
                    irows.append(row)
    I = pd.DataFrame(irows)
    I.to_csv(out / f"impairment_split_{a.app}{sfx}.csv", index=False)
    meta = Q.provenance(dict(args=vars(a), reproduces="05_cv_eval.py repeat 0 (fold/random seed 2000)",
                             reproduction_check=check, lead_thresholds=list(LEADS), min_onsets_for_ci=MIN_CI,
                             fps_shape_rule=f"gradual if min fps in [t-5,t-1] <= {FPS_DIP} x baseline",
                             traffic_shape_rule=f"gradual if median pkts [t-3,t-1] / median [t-13,t-4] < {PKT_DROP}",
                             profile_fields="f1/f2 throughput mean/spread, f3/f4 latency mean/spread, f5 loss (inferred)"))
    (out / f"lead_impairment_{a.app}{sfx}_meta.json").write_text(json.dumps(meta, indent=2, default=str))
    pd.set_option("display.width", 250)
    print(S[["rule", "method", "onsets", "alarms", "alarms_random", "fa_per_hour", "ge1", "ge1_random", "ge2", "ge2_random",
             "ge3", "ge3_random", "ge5", "ge5_random"]].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
