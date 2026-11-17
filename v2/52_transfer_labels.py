"""T10 of docs/FINAL_EXPERIMENTS_PROTOCOL.md: how many labelled target calls does Meet <-> Teams transfer need?

Folds of the transfer experiment (34_transfer.py: union of Meet and Teams profiles, seed 2000 + draw, target onsets
balanced). For target T, test fold k: the transfer source model (random forest on the source calls of the training
folds). k_lab in {5, 10, 20, 40} target calls drawn uniformly from the target calls outside test fold k
(seed 5000 + 100 x draw + 10 x repeat + fold), 4 repeats per draw:
  recalibrate  source model; fa10 threshold chosen on the k_lab target calls (budget rule)
  augment      random forest retrained on the source training calls + the k_lab target calls; fa10 threshold on the
               same k_lab calls (as registered; these scores are in-sample for the augmented model)
Per repeat: share of target onsets warned >= 3 s and FA/h reached on the target test calls (pooled over folds).

Usage (from v2/): python 52_transfer_labels.py --draw 0 ; python 52_transfer_labels.py --combine
Outputs: results/final/t10/draw<r>.csv ; --combine: results/final/t10_transfer_labels.csv (+ png)
"""
import argparse
import importlib.util
import time
from pathlib import Path

import numpy as np
import pandas as pd

import cv_helpers as H
import final_common as F
import qoe_common as Q

_spec = importlib.util.spec_from_file_location("t34", Path(__file__).with_name("34_transfer.py"))
t34 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(t34)
cv = H.cv
OUT = F.OUT / "t10"
KS, REPEATS = (5, 10, 20, 40), 4


def thr_on(sc, base, calls):
    vs, vv, vo = [sc[c] for c in calls], [base[c]["v"] for c in calls], [base[c]["on"] for c in calls]
    return cv.budget_thr(cv.val_table(vs, vv, vo, 1, cv.cands(vs, vv)), 10)


def run(a):
    t0 = time.time()
    base = t34.build("../manifest.csv", F.CACHE)
    Y = {c: Q.make_targets(d["n"], d["on"], 1, Q.LEAD_MAX_S) for c, d in base.items()}
    ids = {app: [c for c in base if base[c]["app"] == app] for app in t34.APPS}
    rows = []
    for T in t34.APPS:
        S = "teams" if T == "meet" else "meet"
        fold_of = H.folds_for(ids["meet"] + ids["teams"], base, seed=2000 + a.draw, balance_ids=ids[T])
        acc = {}                                   # (mode, k_lab, rep) -> list of test parts
        for k in range(cv.K):
            te = [c for c in ids[T] if fold_of[c] == k]
            pool = [c for c in ids[T] if fold_of[c] != k]
            tr = [c for c in ids[S] if fold_of[c] not in (k, (k + 1) % cv.K)]
            Xs = np.concatenate([base[c]["X"][base[c]["v"]] for c in tr])
            ys = np.concatenate([Y[c][base[c]["v"]] for c in tr])
            src = t34.rf().fit(Xs, ys)

            def scores(m, calls):
                cuts = np.cumsum([base[c]["n"] for c in calls])[:-1]
                return dict(zip(calls, np.split(m.predict_proba(np.concatenate([base[c]["X"] for c in calls]))[:, 1],
                                                cuts)))
            s_src = scores(src, te + pool)
            for kl in KS:
                for rep in range(REPEATS):
                    rng = np.random.default_rng(5000 + 100 * a.draw + 10 * rep + k)
                    lab = [pool[i] for i in rng.choice(len(pool), kl, replace=False)]
                    thr = thr_on(s_src, base, lab)
                    acc.setdefault(("recalibrate", kl, rep), []).extend(
                        Q.score_call(Q.alarm_list(s_src[c], thr), base[c]["on"], base[c]["v"], 1) for c in te)
                    Xa = np.concatenate([Xs] + [base[c]["X"][base[c]["v"]] for c in lab])
                    ya = np.concatenate([ys] + [Y[c][base[c]["v"]] for c in lab])
                    m = t34.rf().fit(Xa, ya)
                    s_aug = scores(m, te + lab)
                    thr = thr_on(s_aug, base, lab)
                    acc.setdefault(("augment", kl, rep), []).extend(
                        Q.score_call(Q.alarm_list(s_aug[c], thr), base[c]["on"], base[c]["v"], 1) for c in te)
                    if k == 0:
                        rows_lab = sum(len(base[c]["on"]) for c in lab)
                        acc.setdefault(("onsets_in_labelled", kl, rep), []).append(rows_lab)
            print(f"  {T} draw {a.draw} fold {k + 1}/5 done ({time.time() - t0:.0f} s)", flush=True)
        for (mode, kl, rep), P in acc.items():
            if mode == "onsets_in_labelled":
                continue
            g = Q.aggregate(P)
            rows.append(dict(target=T, draw=a.draw, mode=mode, k_lab=kl, repeat=rep, events=g["events"],
                             share_ge3=sum(p["warned_dw3"] for p in P) / g["events"], recall=g["recall"],
                             fa_per_hour=g["fa_per_hour"],
                             onsets_in_labelled_fold0=acc[("onsets_in_labelled", kl, rep)][0]))
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT / f"draw{a.draw}.csv", index=False)
    F.write_meta(OUT / f"draw{a.draw}_meta.json", "T10", t0, dict(draw=a.draw, k_lab=KS, repeats=REPEATS,
                                                                   seeds="5000 + 100 x draw + 10 x repeat + fold"))
    print(f"saved draw {a.draw} ({time.time() - t0:.0f} s)", flush=True)


def combine(a):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    D = pd.concat([pd.read_csv(OUT / f"draw{r}.csv") for r in F.DRAWS])
    G = D.groupby(["target", "mode", "k_lab"]).agg(
        repeats=("share_ge3", "size"), share_ge3=("share_ge3", "mean"), share_p10=("share_ge3", lambda x: x.quantile(.1)),
        share_p90=("share_ge3", lambda x: x.quantile(.9)), share_min=("share_ge3", "min"), share_max=("share_ge3", "max"),
        fa_per_hour=("fa_per_hour", "mean"), fa_p10=("fa_per_hour", lambda x: x.quantile(.1)),
        fa_p90=("fa_per_hour", lambda x: x.quantile(.9))).reset_index()
    ref = pd.read_csv("results/transfer/transfer.csv")
    ref = ref[ref.rule == "fa10"][["target", "condition", "share_ge3", "fa_per_hour"]]
    G.to_csv(F.OUT / "t10_transfer_labels.csv", index=False)
    ref.to_csv(F.OUT / "t10_transfer_reference.csv", index=False)
    from matplotlib.ticker import NullLocator
    fig, axes = plt.subplots(2, 2, figsize=(10, 6.4), sharex=True, sharey="row")
    fig.patch.set_facecolor("#fcfcfb")
    col = {"recalibrate": "#2a78d6", "augment": "#eb6834"}
    for j, T in enumerate(("meet", "teams")):
        for i, (y, lo, hi, scale) in enumerate((("share_ge3", "share_p10", "share_p90", 100),
                                                ("fa_per_hour", "fa_p10", "fa_p90", 1))):
            ax = axes[i, j]
            ax.set_facecolor("#fcfcfb")
            for mode in ("recalibrate", "augment"):
                g = G[(G.target == T) & (G["mode"] == mode)]
                ax.plot(g.k_lab, scale * g[y], color=col[mode], marker="o", lw=2, label=mode)
                ax.fill_between(g.k_lab, scale * g[lo], scale * g[hi], color=col[mode], alpha=0.15, lw=0)
            for cond, ls in (("in-app", "--"), ("transfer", ":")):
                v = ref[(ref.target == T) & (ref.condition == cond)][y].iloc[0]
                ax.axhline(scale * v, color="#52514e", ls=ls, lw=1)
                ax.text(41, scale * v, f"{cond} {scale * v:.1f}" + ("%" if i == 0 else " FA/h"), fontsize=7.5,
                        color="#52514e", va="bottom", ha="right")
            if i == 1:
                ax.axhline(10, color="#0b0b0b", lw=0.8, alpha=0.5)
                ax.set_yscale("log")
                ax.set_xlabel("labelled target calls", fontsize=8.5, color="#52514e")
            else:
                ax.set_title(f"target {T.capitalize()}", fontsize=9.5, loc="left", color="#0b0b0b")
            ax.set_xscale("log")
            ax.xaxis.set_minor_locator(NullLocator())
            ax.set_xticks(KS)
            ax.set_xticklabels([str(k) for k in KS])
            ax.grid(color="#e4e3df", lw=0.6)
            for sp in ("top", "right"):
                ax.spines[sp].set_visible(False)
            ax.tick_params(colors="#52514e", labelsize=8)
    axes[0, 0].set_ylabel("target onsets warned ≥ 3 s ahead (%)", fontsize=8.5, color="#52514e")
    axes[1, 0].set_ylabel("false alarms per hour on target test calls\n(line: 10 FA/h budget)", fontsize=8.5,
                          color="#52514e")
    axes[0, 0].legend(fontsize=8, frameon=False, loc="upper right")
    fig.suptitle("Transfer with a few labelled target calls (fa10; mean of 20 draws, band = 10th-90th percentile)",
                 x=0.01, ha="left", fontsize=10.5, color="#0b0b0b")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(F.OUT / "t10_transfer_labels.png", dpi=170, facecolor=fig.get_facecolor())
    pd.set_option("display.width", 250)
    k = G.copy()
    for c in [c for c in G.columns if c.startswith("share")]:
        k[c] = (100 * k[c]).round(1)
    print(k.round(2).to_string(index=False))
    print(ref.round(3).to_string(index=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draw", type=int, default=0)
    ap.add_argument("--combine", action="store_true")
    a = ap.parse_args()
    combine(a) if a.combine else run(a)


if __name__ == "__main__":
    main()
