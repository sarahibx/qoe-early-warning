"""T2 of docs/FINAL_EXPERIMENTS_PROTOCOL.md: warned share across false-alarm budgets (operating curve).

For random forest IP/UDP, random forest IP/UDP + RTP, the traffic-change rule and random alarms, Meet and Teams,
h in {1, 3, 5}: thresholds chosen on validation calls for 1, 2, 5, 10 and 20 FA/h (42_score_store.py, the protocol's
budget rule), share of onsets warned >= 3 s and the FA/h reached on test calls; five-draw mean with profile-level
bootstrap CIs (B = 2000); paired differences model - random and model - traffic rule. The 10 FA/h cells must equal the
main grid (asserted).

Usage (from v2/): python 44_operating_curve.py
Outputs: results/final/t2_operating_curve.csv, t2_operating_curve_diffs.csv, t2_operating_curve_<app>.png, _meta.json
"""
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import final_common as F

APPS = ("meet", "teams")
HS = (1, 3, 5)
BUDGETS = (1, 2, 5, 10, 20)
METHODS = {("ipudp", "random_forest"): "Network model, IP/UDP", ("rtp", "random_forest"): "Network model, IP/UDP + RTP",
           ("ipudp", "traffic_change"): "Traffic-change rule", ("ipudp", "random"): "Random alarms"}
# categorical slots 1-3 of the validated default palette (as in 39_event_study.py), chance reference in neutral gray;
# marker and line style as secondary encoding
STYLE = {("ipudp", "random_forest"): dict(color="#2a78d6", marker="o", ls="-"),
         ("rtp", "random_forest"): dict(color="#eb6834", marker="s", ls="-"),
         ("ipudp", "traffic_change"): dict(color="#1baf7a", marker="^", ls="--"),
         ("ipudp", "random"): dict(color="#8a8984", marker="v", ls=":")}
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"


def main():
    t0 = time.time()
    main_sum = pd.read_csv("results/main/settings_summary.csv")
    rows, drows, budget_met = [], [], {}
    for app in APPS:
        base, cids = F.load_base(app)
        ids = sorted(cids)
        W = F.weights(len(ids))
        stores = {s: [F.load_store(app, s, r) for r in F.DRAWS] for s in ("ipudp", "rtp")}
        assert all(sorted(st["cids"]) == ids for s in stores for st in stores[s])
        for h in HS:
            res = {}
            for (s, m), name in METHODS.items():
                for b in BUDGETS:
                    P = [F.parts_for(st, base, m, h, f"fa{b}") for st in stores[s]]
                    res[(s, m, b)] = F.five_draw(P, ids, W)
                    met = [fk["budget_met"][(m, h)][f"fa{b}"] for st in stores[s] for fk in st["folds"].values()]
                    r = dict(app=app, h=h, setting=s, method=m, label=name, budget=b,
                             folds_budget_met=f"{sum(met)}/{len(met)}")
                    for k in ("share_ge3", "fa_per_hour", "recall", "precision"):
                        pt, per, arr = res[(s, m, b)][k]
                        lo, hi = F.ci(arr)
                        r.update({k: pt, f"{k}_lo": lo, f"{k}_hi": hi, f"{k}_min": np.nanmin(per),
                                  f"{k}_max": np.nanmax(per)})
                    rows.append(r)
                    if b == 10:                                   # pipeline check against the main grid
                        q = main_sum[(main_sum.app == app) & (main_sum.setting == s) & (main_sum.method == m)
                                     & (main_sum.rule == "fa10") & (main_sum.h == h)].iloc[0]
                        assert abs(q.share_ge3 - r["share_ge3"]) < 1e-12 and abs(q.fa_per_hour - r["fa_per_hour"]) < 1e-9
            for b in BUDGETS:
                for s in ("ipudp", "rtp"):
                    for ref in ("random", "traffic_change"):
                        a, c = res[(s, "random_forest", b)], res[("ipudp", ref, b)]
                        d = dict(app=app, h=h, budget=b, comparison=f"model ({s}) - {ref}")
                        for k in ("share_ge3", "fa_per_hour"):
                            lo, hi = F.ci(a[k][2] - c[k][2])
                            d.update({k: a[k][0] - c[k][0], f"{k}_lo": lo, f"{k}_hi": hi})
                        drows.append(d)
                a, c = res[("rtp", "random_forest", b)], res[("ipudp", "random_forest", b)]
                d = dict(app=app, h=h, budget=b, comparison="RTP - IP/UDP (model)")
                for k in ("share_ge3", "fa_per_hour"):
                    lo, hi = F.ci(a[k][2] - c[k][2])
                    d.update({k: a[k][0] - c[k][0], f"{k}_lo": lo, f"{k}_hi": hi})
                drows.append(d)
    T, D = pd.DataFrame(rows), pd.DataFrame(drows)
    F.OUT.mkdir(parents=True, exist_ok=True)
    T.to_csv(F.OUT / "t2_operating_curve.csv", index=False)
    D.to_csv(F.OUT / "t2_operating_curve_diffs.csv", index=False)
    for app in APPS:
        plot(T[T.app == app], app)
    F.write_meta(F.OUT / "t2_operating_curve_meta.json", "T2", t0, dict(budgets=BUDGETS, horizons=HS))
    pd.set_option("display.width", 250)
    k = T[["app", "h", "label", "budget", "share_ge3", "share_ge3_lo", "share_ge3_hi", "fa_per_hour",
           "fa_per_hour_lo", "fa_per_hour_hi", "folds_budget_met"]].copy()
    for c in ("share_ge3", "share_ge3_lo", "share_ge3_hi"):
        k[c] = (100 * k[c]).round(1)
    print(k.round(2).to_string(index=False))
    dd = D[D.h == 1].copy()
    for c in ("share_ge3", "share_ge3_lo", "share_ge3_hi"):
        dd[c] = (100 * dd[c]).round(1)
    print(dd.round(2).to_string(index=False))


def plot(T, app):
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.8), sharey=True)
    fig.patch.set_facecolor(SURFACE)
    for ax, h in zip(axes, HS):
        ax.set_facecolor(SURFACE)
        for key, name in METHODS.items():
            g = T[(T.h == h) & (T.setting == key[0]) & (T.method == key[1])].sort_values("budget")
            st = STYLE[key]
            ax.errorbar(g.fa_per_hour, 100 * g.share_ge3,
                        yerr=[100 * (g.share_ge3 - g.share_ge3_lo), 100 * (g.share_ge3_hi - g.share_ge3)],
                        xerr=[g.fa_per_hour - g.fa_per_hour_lo, g.fa_per_hour_hi - g.fa_per_hour],
                        color=st["color"], marker=st["marker"], ls=st["ls"], lw=2, ms=6, capsize=0, elinewidth=1,
                        alpha=0.95, label=name)
        ax.set_xscale("log")
        ax.set_xticks([1, 2, 5, 10, 20, 40])
        ax.set_xticklabels(["1", "2", "5", "10", "20", "40"])
        ax.set_title(f"h = {h} s", fontsize=9.5, color=INK, loc="left")
        ax.set_xlabel("false alarms per hour reached on test calls", fontsize=8.5, color=INK2)
        ax.grid(color=GRID, lw=0.6)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        for sp in ("left", "bottom"):
            ax.spines[sp].set_color(GRID)
        ax.tick_params(colors=INK2, labelsize=8)
    axes[0].set_ylabel("onsets warned ≥ 3 s ahead (%)", fontsize=8.5, color=INK2)
    axes[0].legend(fontsize=8, frameon=False, loc="upper left")
    fig.suptitle(f"{app.capitalize()}: warned share against false-alarm rate (validation budgets 1, 2, 5, 10, 20 FA/h; "
                 "mean of five partitions, 95% CI)", x=0.01, ha="left", fontsize=10.5, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(F.OUT / f"t2_operating_curve_{app}.png", dpi=180, facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == "__main__":
    main()
