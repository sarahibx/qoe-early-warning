"""Remaining analyses without new training (docs/NEXT_STEPS_PLAN.md, step 6.1-6.4).

1. Label-network disagreement: the 16 onsets of results/onsets_label_network_disagree.csv (Teams 11 in 5 calls,
   Webex 5) are onsets whose received-frame label is not matched by downlink traffic. How often each method warns
   them, and the primary endpoint and its H2 / H3 differences with them removed (fa10, h = 1, five-draw mean,
   call-level bootstrap with the main-grid resamples). Per-onset outcomes from results/main/pre_onset_state_onsets.csv.
2. Trade-off figure: share warned >= 3 s against the FA/h reached on test, at the validation-chosen budgets 5 / 10 /
   20 FA/h and the valF1 threshold, h = 1, five-draw means with 95% CIs (results/main/settings_summary.csv).
3. Delivered warning: share of all onsets warned with delivered warning >= x s, x = 0 ... 10 (fa10, h = 1), per
   method, five-draw mean (per-onset outcomes as in 1).
4. Webex descriptive table (14 calls with an onset: counts and point estimates only).
Outputs: results/analysis/*.csv, *.png, small_analyses_meta.json

Usage (from v2/): python 40_small_analyses.py
"""
import json
import pickle
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import cv_helpers as H
import qoe_common as Q

cv = H.cv
M = Path("results/main")
OUT = Path("results/analysis")
B = 1000
# fixed categorical order (default palette slots 1-5) + a distinct marker per series (identity never colour-only)
SERIES = [("random_forest", "ipudp", "Random forest, IP/UDP", "#2a78d6", "o"),
          ("random_forest", "rtp", "Random forest, RTP", "#eb6834", "s"),
          ("traffic_change", "ipudp", "Traffic-change rule", "#1baf7a", "^"),
          ("telemetry_rf", "ipudp", "Receiver telemetry (privileged)", "#eda100", "D"),
          ("random", "ipudp", "Random alarms", "#e87ba4", "v")]
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
NAMES = {"meet": "Meet", "teams": "Teams", "webex": "Webex (descriptive)"}


def style(ax):
    ax.set_facecolor(SURF)
    ax.grid(color=GRID, linewidth=0.6)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=8)


def all_calls(app):
    return sorted(pickle.load(open(M / f"cv_in_lab_{app}_shift1_rtpcalls_draw0_parts.pkl", "rb"))["order"])


# ------------------------------------------------------------------ 1. disagreement onsets
def disagreement(E):
    F = pd.read_csv(Path("results") / "onsets_label_network_disagree.csv")
    flag = set(zip(F.call_id, F.onset_row))
    E = E.copy()
    E["disagree"] = [(c, t) in flag for c, t in zip(E.call_id, E.t)]
    assert E[(E.method == "random_forest") & (E.setting == "ipudp") & (E.draw == 0)].disagree.sum() == len(F)
    rows, prow = [], []
    for app in ("teams", "webex"):
        A = E[E.app == app]
        for (meth, st), g in A.groupby(["method", "setting"]):
            gd = g[g.disagree]
            rows.append(dict(app=app, method=meth, setting=st, disagree_onsets=int(gd.shape[0] / 5),
                             share_ge3_disagree=gd.warned_ge3.mean(), share_ge3_other=g[~g.disagree].warned_ge3.mean(),
                             share_ge3_all=g.warned_ge3.mean()))
    D = pd.DataFrame(rows)
    # primary endpoint with / without the flagged onsets (Teams; Webex point estimates only)
    for app in ("teams", "webex"):
        ids = all_calls(app)
        W = cv.boot_weights(ids, B)
        pos = {c: i for i, c in enumerate(ids)}
        A = E[E.app == app]
        arr = {}
        for (meth, st), g in A.groupby(["method", "setting"]):
            for excl in (False, True):
                h = g[~g.disagree] if excl else g
                ev = np.zeros(len(ids))
                d3 = np.zeros(len(ids))
                per = h.groupby("call_id").agg(n=("warned_ge3", "size"), w=("warned_ge3", "sum"))
                for c, r in per.iterrows():
                    ev[pos[c]] = r.n / 5.0          # onsets of the call (rows are 5 draws per onset)
                    d3[pos[c]] = r.w / 5.0          # draw-averaged warned >= 3 s
                with np.errstate(all="ignore"):
                    arr[(meth, st, excl)] = (d3.sum() / ev.sum(), (W @ d3) / (W @ ev))
        for (meth, st, excl), (pt, bs) in arr.items():
            lo, hi = (np.nan, np.nan) if app == "webex" else cv.ci(bs)
            prow.append(dict(app=app, kind="share_ge3", method=meth, setting=st,
                             onsets="without disagreement onsets" if excl else "all onsets", estimate=pt, lo=lo, hi=hi))
        if app == "teams":
            for name, ka, kb in (("H2 model - traffic", ("random_forest", "ipudp"), ("traffic_change", "ipudp")),
                                 ("H3 RTP - IP/UDP", ("random_forest", "rtp"), ("random_forest", "ipudp")),
                                 ("model - telemetry_rf", ("random_forest", "ipudp"), ("telemetry_rf", "ipudp"))):
                for excl in (False, True):
                    pa, ba = arr[ka + (excl,)]
                    pb, bb = arr[kb + (excl,)]
                    lo, hi = cv.ci(ba - bb)
                    prow.append(dict(app=app, kind=name, method=f"{ka[0]}|{ka[1]} - {kb[0]}|{kb[1]}", setting="",
                                     onsets="without disagreement onsets" if excl else "all onsets",
                                     estimate=pa - pb, lo=lo, hi=hi))
    return D, pd.DataFrame(prow)


# ------------------------------------------------------------------ 2. trade-off figure
def tradeoff():
    S = pd.read_csv(M / "settings_summary.csv")
    S = S[(S.h == 1)]
    rules = ["fa5", "fa10", "fa20", "valF1"]
    keep = []
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.2), sharey=True)
    fig.patch.set_facecolor(SURF)
    for ax, app in zip(axes, ("meet", "teams", "webex")):
        style(ax)
        for meth, st, label, col, mk in SERIES:
            g = S[(S.app == app) & (S.method == meth) & (S.setting == st)].set_index("rule").loc[rules]
            x, y = g.fa_per_hour.to_numpy(), g.share_ge3.to_numpy()
            if app != "webex":
                ax.errorbar(x, y, yerr=[y - g.share_ge3_lo.to_numpy(), g.share_ge3_hi.to_numpy() - y], fmt="none",
                            ecolor=col, elinewidth=1, alpha=0.5, capsize=0)
            ax.plot(x, y, color=col, linewidth=2, marker=mk, markersize=6, label=label,
                    markeredgecolor=SURF, markeredgewidth=1.2)
            for rule, xi, yi in zip(rules, x, y):
                keep.append(dict(app=app, method=meth, setting=st, rule=rule, fa_per_hour=xi, share_ge3=yi))
        ax.set_title(NAMES[app], fontsize=10, color=INK, loc="left")
        ax.set_xscale("log")
        ax.set_xticks([2, 5, 10, 20, 50, 100, 200])
        ax.set_xticklabels(["2", "5", "10", "20", "50", "100", "200"])
        ax.set_xlabel("false alarms per hour reached on test (log)", fontsize=8.5, color=INK2)
    axes[0].set_ylabel("share of onsets warned ≥ 3 s", fontsize=8.5, color=INK2)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=5, frameon=False, fontsize=8.5,
               bbox_to_anchor=(0.5, 0.995))
    fig.text(0.01, 0.005, "Points per method, left to right: thresholds chosen on validation for 5, 10, 20 FA/h and "
             "max F1. h = 1, mean of five fold draws; bars: 95% CI (none for Webex).", fontsize=7.5, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 0.92))
    fig.savefig(OUT / "tradeoff.png", dpi=180, facecolor=SURF)
    return pd.DataFrame(keep)


# ------------------------------------------------------------------ 3. delivered warning
def delivered(E):
    xs = np.arange(0, 11)
    rows = []
    for app in ("meet", "teams", "webex"):
        for meth, st, *_ in SERIES:
            g = E[(E.app == app) & (E.method == meth) & (E.setting == st)]
            if g.empty:
                continue
            for x in xs:
                per_draw = g.assign(hit=g.delivered_s >= x).groupby("draw").hit.mean()
                rows.append(dict(app=app, method=meth, setting=st, x=int(x), share=per_draw.mean(),
                                 share_min=per_draw.min(), share_max=per_draw.max()))
    R = pd.DataFrame(rows)
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.9), sharey=True)
    fig.patch.set_facecolor(SURF)
    for ax, app in zip(axes, ("meet", "teams", "webex")):
        style(ax)
        for meth, st, label, col, mk in SERIES:
            g = R[(R.app == app) & (R.method == meth) & (R.setting == st)]
            if g.empty:
                continue
            ax.plot(g.x, g.share, color=col, linewidth=2, marker=mk, markersize=5, label=label,
                    markeredgecolor=SURF, markeredgewidth=1)
        ax.axvline(3, color=INK2, linewidth=0.8, linestyle="--")
        ax.set_title(NAMES[app], fontsize=10, color=INK, loc="left")
        ax.set_xlabel("delivered warning at least x seconds", fontsize=8.5, color=INK2)
    axes[0].set_ylabel("share of onsets", fontsize=8.5, color=INK2)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=5, frameon=False, fontsize=8.5,
               bbox_to_anchor=(0.5, 0.995))
    fig.text(0.01, 0.005, "Threshold chosen on validation for 10 false alarms/h, h = 1; mean of five fold draws. "
             "Dashed line: the primary endpoint (3 s).", fontsize=7.5, color=INK2)
    fig.tight_layout(rect=(0, 0.04, 1, 0.92))
    fig.savefig(OUT / "delivered_warning.png", dpi=180, facecolor=SURF)
    return R


# ------------------------------------------------------------------ 4. Webex table
def webex():
    S = pd.read_csv(M / "settings_summary.csv")
    S = S[(S.app == "webex") & (S.h == 1) & S.rule.isin(["fa10", "valF1"])
          & S.method.isin(["random_forest", "traffic_change", "random", "telemetry_rf", "telemetry_rf_d0", "logreg",
                           "hgb"])]
    T = S[["setting", "rule", "method", "events", "calls_with_onset", "calls", "share_ge3", "share_ge3_min",
           "share_ge3_max", "recall", "precision", "f1", "fa_per_hour"]].sort_values(["rule", "setting", "method"])
    h1 = pd.read_csv(M / "h1_timing.csv")
    h1 = h1[h1.app == "webex"][["app", "usable_calls", "used_onsets", "pre_ms_mean", "control_ms_mean", "d_ms",
                                "d_ms_share_positive"]]
    return T, h1


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    E = pd.read_csv(M / "pre_onset_state_onsets.csv")
    D, P = disagreement(E)
    D.to_csv(OUT / "disagreement_onsets.csv", index=False)
    P.to_csv(OUT / "disagreement_endpoint.csv", index=False)
    T = tradeoff()
    T.to_csv(OUT / "tradeoff.csv", index=False)
    R = delivered(E)
    R.to_csv(OUT / "delivered_warning.csv", index=False)
    W, h1 = webex()
    W.to_csv(OUT / "webex_descriptive.csv", index=False)
    h1.to_csv(OUT / "webex_h1_descriptive.csv", index=False)
    (OUT / "small_analyses_meta.json").write_text(json.dumps(Q.provenance(dict(
        bootstrap=B, bootstrap_seed=cv.BOOT_SEED, sources=["results/main/settings_summary.csv",
                                                           "results/main/pre_onset_state_onsets.csv",
                                                           "results/onsets_label_network_disagree.csv"])),
        indent=2, default=str))
    pd.set_option("display.width", 250)
    print(D.round(3).to_string(index=False))
    print(P.round(3).to_string(index=False))
    print(R[R.x.isin([0, 1, 3, 5, 8])].pivot_table(index=["app", "method", "setting"], columns="x",
                                                    values="share").round(3).to_string())
    print(W.round(3).to_string(index=False))
    print(h1.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
