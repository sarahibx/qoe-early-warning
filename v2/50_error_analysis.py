"""T8 of docs/FINAL_EXPERIMENTS_PROTOCOL.md: error analysis of the primary run (random forest, IP/UDP, h = 1, fa10).

Onsets: warned (delivered >= 3 s) / late (credited, < 3 s) / missed, per draw (each onset-draw pair weight 1/5).
Attributes: depth (min fps over the episode / baseline), episode duration (flag: runs to call end), baseline fps,
pre-onset byte and iat_std change (mean of rows t-3..t-1 / median of rows t-13..t-4, minus 1), profile throughput
mean f1, throughput variability f2/f1, latency f3. Difference warned - missed with a call-cluster bootstrap
(B = 2000).
False alarms: change measures at the alarm row s (mean rows s-2..s / median rows s-12..s-3, minus 1), context class
(near an onset within s+1..s+15 / within 15 s after an episode / call without onset / other), against all other
monitored labelled rows of the same calls.
Example timelines: Teams, draw 0, one warned onset, one missed onset, one false alarm chosen at random (seed 7).

Usage (from v2/): python 50_error_analysis.py
Outputs: results/final/t8_onsets.csv, t8_onset_groups.csv, t8_false_alarms.csv, t8_false_alarm_summary.csv,
t8_example_<kind>.png, _meta.json
"""
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q

APPS = ("meet", "teams")
ATTRS = ("depth", "duration_s", "baseline_fps", "bytes_change", "iat_change", "thr_mean_kbps", "thr_cv", "latency_ms")
INK, INK2, GRID, SURF, BLUE, ORANGE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#2a78d6", "#eb6834"


def change(x, s, now=(2, 0), ref=(12, 3)):
    """mean of rows s-now[0]..s-now[1] / median of rows s-ref[0]..s-ref[1] - 1 (NaN if < 3 reference rows or 0)."""
    a = x[max(0, s - now[0]):s - now[1] + 1]
    r = x[max(0, s - ref[0]):max(0, s - ref[1] + 1)]
    if len(a) == 0 or len(r) < 3:
        return np.nan
    m = np.median(r)
    return float(a.mean() / m - 1) if m > 0 else np.nan


def episode_runs(d):
    ep = Q.episode_mask(d["fps"], d["on"], d["en"], d["bases"])
    runs = {}
    for t in d["on"]:
        u = t
        while u + 1 < d["n"] and ep[u + 1]:
            u += 1
        runs[int(t)] = (int(t), u)
    return ep, runs


def main():
    t0 = time.time()
    onset_rows, fa_rows, ref_rows, group_rows, fa_summ = [], [], [], [], []
    examples = {}
    for app in APPS:
        base, _, cids, cols = F.s42.load_app(app, "ipudp", F.CACHE)
        ids = sorted(cids)
        ib, ii = cols.index("bytes"), cols.index("iat_std")
        stores = [F.load_store(app, "ipudp", r) for r in F.DRAWS]
        info = {}
        for c in ids:
            d = base[c]
            ep, runs = episode_runs(d)
            f = F.fields(c)
            info[c] = dict(ep=ep, runs=runs, f=f, ends=[u for (_, u) in runs.values()])
        for r, st in enumerate(stores):
            P = F.parts_for(st, base, "random_forest", 1, "fa10")
            for c in ids:
                d, p, inf = base[c], P[c], info[c]
                xb, xi = d["X"][:, ib], d["X"][:, ii]
                matched = set()
                for t, lead in zip(p["onsets"], p["onset_leads"]):
                    a, u = inf["runs"][t]
                    cls = "missed" if lead is None else ("warned" if lead - 1 - Q.PROCESSING_S >= 3 else "late")
                    if lead is not None:
                        matched.add(t - lead)
                    onset_rows.append(dict(app=app, draw=r, call_id=c, t=t, cls=cls,
                                           depth=float(np.nanmin(d["fps"][a:u + 1]) / d["bases"][t]),
                                           duration_s=u - a + 1, to_call_end=u == d["n"] - 1,
                                           baseline_fps=float(d["bases"][t]),
                                           bytes_change=change(xb, t - 1, (2, 0), (12, 3)),
                                           iat_change=change(xi, t - 1, (2, 0), (12, 3)),
                                           thr_mean_kbps=inf["f"][0], thr_cv=inf["f"][1] / inf["f"][0],
                                           latency_ms=inf["f"][2]))
                fa_set = set()
                for s in p["alarm_times"]:
                    if s in matched or not d["v"][s]:
                        continue
                    fa_set.add(s)
                    if any(s + 1 <= t <= s + 15 for t in d["on"]):
                        ctx = "near an onset"
                    elif any(1 <= s - e <= 15 for e in inf["ends"]):
                        ctx = "after an episode"
                    elif len(d["on"]) == 0:
                        ctx = "call without onset"
                    else:
                        ctx = "other"
                    fa_rows.append(dict(app=app, draw=r, call_id=c, s=int(s), context=ctx,
                                        bytes_change=change(xb, s), iat_change=change(xi, s)))
                if r == 0:
                    for s in np.flatnonzero(d["v"] & Q.monitored(d["n"])):
                        if s not in fa_set:
                            ref_rows.append(dict(app=app, call_id=c, s=int(s), bytes_change=change(xb, s),
                                                 iat_change=change(xi, s)))
            if app == "teams" and r == 0:
                examples = dict(P=P, base=base, store=st, ids=ids, ib=ib, ii=ii)
        # --- group comparison (onsets), call-cluster bootstrap over onset-draw pairs
        O = pd.DataFrame([x for x in onset_rows if x["app"] == app])
        W = F.weights(len(ids))
        idx = {c: i for i, c in enumerate(ids)}
        Mi = np.zeros((len(ids), len(O)))
        Mi[[idx[c] for c in O.call_id], np.arange(len(O))] = 1.0
        Wo = W @ Mi
        for cls in ("warned", "late", "missed"):
            g = (O.cls == cls).to_numpy()
            row = dict(app=app, group=cls, share=g.mean(), onset_draw_pairs=int(g.sum()))
            for at in ATTRS:
                x = O[at].to_numpy(float)
                row[f"{at}_mean"] = float(np.nanmean(x[g])) if g.any() else np.nan
                row[f"{at}_median"] = float(np.nanmedian(x[g])) if g.any() else np.nan
            group_rows.append(row)
        row = dict(app=app, group="warned - missed")
        gw, gm = (O.cls == "warned").to_numpy(), (O.cls == "missed").to_numpy()
        for at in ATTRS:
            x = O[at].to_numpy(float)
            fin = np.isfinite(x)
            xw, xm = np.where(gw & fin, x, 0), np.where(gm & fin, x, 0)
            with np.errstate(all="ignore"):
                bs = (Wo @ xw) / (Wo @ (gw & fin)) - (Wo @ xm) / (Wo @ (gm & fin))
            lo, hi = F.ci(bs)
            row.update({f"{at}_mean": float(np.nanmean(x[gw]) - np.nanmean(x[gm])), f"{at}_lo": lo, f"{at}_hi": hi})
        group_rows.append(row)
        # --- false alarms vs reference rows
        FA = pd.DataFrame([x for x in fa_rows if x["app"] == app])
        RF = pd.DataFrame([x for x in ref_rows if x["app"] == app])
        for ctx, g in FA.groupby("context"):
            fa_summ.append(dict(app=app, kind="context", context=ctx, share=len(g) / len(FA),
                                per_draw=len(g) / 5))
        for meas in ("bytes_change", "iat_change"):
            fa_x, rf_x = FA[meas].dropna(), RF[meas].dropna()
            # call-cluster bootstrap of the difference in means (FA rows weight 1/5)
            fsum, fcnt = np.zeros(len(ids)), np.zeros(len(ids))
            rsum, rcnt = np.zeros(len(ids)), np.zeros(len(ids))
            for c, v in zip(FA.loc[fa_x.index, "call_id"], fa_x):
                fsum[idx[c]] += v / 5
                fcnt[idx[c]] += 1 / 5
            for c, v in zip(RF.loc[rf_x.index, "call_id"], rf_x):
                rsum[idx[c]] += v
                rcnt[idx[c]] += 1
            with np.errstate(all="ignore"):
                bs = (W @ fsum) / (W @ fcnt) - (W @ rsum) / (W @ rcnt)
            lo, hi = F.ci(bs)
            fa_summ.append(dict(app=app, kind="change", context=meas, fa_mean=fa_x.mean(), fa_median=fa_x.median(),
                                ref_mean=rf_x.mean(), ref_median=rf_x.median(), diff=fa_x.mean() - rf_x.mean(),
                                diff_lo=lo, diff_hi=hi, fa_share_le_m30=(fa_x <= -0.3).mean(),
                                ref_share_le_m30=(rf_x <= -0.3).mean()))
        fa_summ.append(dict(app=app, kind="count", context="false alarms per draw", per_draw=len(FA) / 5,
                            share=FA.call_id.nunique() / len(ids)))
    pd.DataFrame(onset_rows).to_csv(F.OUT / "t8_onsets.csv", index=False)
    pd.DataFrame(fa_rows).to_csv(F.OUT / "t8_false_alarms.csv", index=False)
    G, S = pd.DataFrame(group_rows), pd.DataFrame(fa_summ)
    G.to_csv(F.OUT / "t8_onset_groups.csv", index=False)
    S.to_csv(F.OUT / "t8_false_alarm_summary.csv", index=False)
    chosen = plot_examples(examples)
    F.write_meta(F.OUT / "t8_error_analysis_meta.json", "T8", t0, dict(examples=chosen, example_seed=7))
    pd.set_option("display.width", 250)
    print(G.round(3).T.to_string())
    print(S.round(3).to_string(index=False))
    print(chosen)


def plot_examples(E):
    rng = np.random.default_rng(7)
    P, base, st, ids = E["P"], E["base"], E["store"], E["ids"]
    warned, missed, fas = [], [], []
    for c in ids:
        p, d = P[c], base[c]
        matched = set()
        for t, lead in zip(p["onsets"], p["onset_leads"]):
            if lead is None:
                missed.append((c, t))
            else:
                matched.add(t - lead)
                if lead - 1 - Q.PROCESSING_S >= 3:
                    warned.append((c, t))
        fas += [(c, s) for s in p["alarm_times"] if s not in matched and d["v"][s]]
    chosen = {}
    for kind, pool in (("warned", warned), ("missed", missed), ("false_alarm", fas)):
        c, x = pool[int(rng.integers(len(pool)))]
        chosen[kind] = dict(call_id=c, second=int(x), pool=len(pool))
        timeline(kind, c, x, E)
    return chosen


def timeline(kind, c, x, E):
    d, st = E["base"][c], E["store"]
    k = st["fold_of"][c]
    fk = st["folds"][k]
    sc = fk["scores"][("random_forest", 1)][c]
    thr = fk["thr"][("random_forest", 1)]["fa10"]
    p = E["P"][c]
    tt = np.arange(d["n"])
    fig, ax = plt.subplots(4, 1, figsize=(8, 6.4), sharex=True)
    fig.patch.set_facecolor(SURF)
    ax[0].plot(tt, d["fps"], color=BLUE, lw=2, label="received fps")
    ax[0].plot(tt, d["bases"], color=INK2, lw=1, ls="--", label="baseline")
    ax[0].plot(tt, 0.6 * d["bases"], color=INK2, lw=0.8, ls=":", label="onset level (0.6 x baseline)")
    ax[1].plot(tt, d["X"][:, E["ib"]] / 1e3, color=BLUE, lw=2)
    ax[2].plot(tt, d["X"][:, E["ii"]] * 1e3, color=BLUE, lw=2)
    ax[3].plot(tt, sc, color=BLUE, lw=2, label="model score")
    ax[3].axhline(thr, color=INK2, lw=1, ls="--", label="threshold (10 FA/h, from validation)")
    titles = ["received frame rate (fps)", "downlink bytes per second (kB)", "packet inter-arrival std (ms)",
              "random-forest score"]
    for a, ttl in zip(ax, titles):
        a.set_facecolor(SURF)
        for t in d["on"]:
            a.axvline(t, color=INK, lw=1.2, ls="-.")
        for s in p["alarm_times"]:
            a.axvline(s, color=ORANGE, lw=1.5)
        a.set_title(ttl, fontsize=9, loc="left", color=INK)
        a.grid(color=GRID, lw=0.6)
        a.tick_params(colors=INK2, labelsize=8)
        for sp in ("top", "right"):
            a.spines[sp].set_visible(False)
    ax[0].legend(fontsize=7, frameon=False, loc="lower left")
    ax[3].legend(fontsize=7, frameon=False, loc="upper left")
    ax[3].set_xlabel("seconds since call start (dash-dot: onsets; orange: alarms; first 10 s not monitored)",
                     fontsize=8, color=INK2)
    lab = {"warned": f"Warned onset at {x} s", "missed": f"Missed onset at {x} s",
           "false_alarm": f"False alarm at {x} s"}[kind]
    fig.suptitle(f"Teams, example chosen at random: {lab}", x=0.01, ha="left", fontsize=10.5, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(F.OUT / f"t8_example_{kind}.png", dpi=170, facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == "__main__":
    main()
