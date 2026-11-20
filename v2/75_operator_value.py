"""W5 of docs/FINAL_EXPERIMENTS_PROTOCOL.md (Round 6): an operator's view.

Part A (cost-benefit). Random forest, IP/UDP, h = 1, budgets 1-20 FA/h (R1 rule). Measured per monitored hour (all
seconds >= 10): alarms, false alarms, correct alarms (credit an onset with a delivered warning >= 3 s; secondary: any
credit), degraded seconds of the episodes they warn (U3 episode). ASSUMED: q (0.2, 0.5, 0.8), f (0.25, 0.5, 1.0),
c (0, 1, 5). saved = q f x (episode seconds of correctly warned onsets) per hour; cost = c x alarms per hour;
net = saved - cost; saved per false alarm = saved / false alarms. Five-draw means, profile-level CIs.
Part B (reasons). Every fa10 alarm on the test calls of the 25 fold-draw combinations; fold models refitted (stored
scores reproduced at float32, asserted); TreeSHAP (alarm class) summed by feature family; the top family and the
row's own value change give one of eight registered reasons. Stability across fold draws for alarms (call, second)
raised in >= 2 draws.

Usage (from v2/): python 75_operator_value.py
Outputs: results/final/w5_costbenefit_inputs.csv, w5_costbenefit_grid.csv, w5_alarm_reasons.csv,
         w5_reason_summary.csv, w5_reason_stability.csv (+ meta); figures/fig11_costbenefit.{pdf,png}
"""
import importlib.util
import itertools
import time
from pathlib import Path

import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q

s42 = F.s42
BUDGETS = (1, 2, 5, 10, 20)
QS, FS, CS = (0.2, 0.5, 0.8), (0.25, 0.5, 1.0), (0, 1, 5)
FAMILIES = {
    "byte rate": ["bytes", "bytes_rel10", "bytes_m3", "bytes_m5", "bytes_std5", "bytes_slope5"],
    "packet rate": ["pkts", "pkts_rel10", "pkts_m3", "pkts_m5", "pkts_std5", "pkts_slope5"],
    "bursts": ["bursts", "bursts_rel10", "bursts_m3", "bursts_m5", "bursts_std5", "bursts_slope5"],
    "packet timing": ["iat_mean", "iat_std", "iat_max", "iat_mean_rel10", "iat_mean_m3", "iat_mean_m5",
                      "iat_mean_std5", "iat_mean_slope5"],
    "packet size": ["len_mean", "len_std", "len_min", "len_max", "len_med"],
    "silence": ["silent"]}
SHORT = {1: "bytes fell", 2: "bytes rose", 3: "packets fell", 4: "packets rose", 5: "timing", 6: "bursts",
         7: "sizes", 8: "silent second"}


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


r1 = _load("r1", "54_low_budget.py")
u3 = _load("u3", "66_operator_view.py")


# ------------------------------------------------------------------------------------------------ Part A
def call_sums(p, eps):
    """Per-call sums for one scored call: alarms, false alarms, monitored hours, correct (dw >= 3 s and any), and
    the episode seconds of the onsets warned >= 3 s / warned at all."""
    L = {int(t): e[0] for t, e in zip(sorted(p["onsets"]), eps)}
    tr = {int(t): e[1] for t, e in zip(sorted(p["onsets"]), eps)}
    c3 = [t for t, ld in zip(p["onsets"], p["onset_leads"]) if ld is not None and ld - 1 - Q.PROCESSING_S >= 3]
    ca = [t for t, ld in zip(p["onsets"], p["onset_leads"]) if ld is not None]
    return dict(al=p["alarms"], fa=Q.false_alarms(p), hr=p["hours_all"], c3=len(c3), ca=len(ca),
                s3=sum(L[t] for t in c3), sa=sum(L[t] for t in ca), tr3=sum(tr[t] for t in c3))


def part_a():
    inputs, grid = [], []
    for app in ("meet", "teams"):
        base, cids = F.load_base(app)
        ids = sorted(cids)
        W = F.weights(len(ids))
        eps = {c: u3.episodes(base[c]) for c in ids}
        stores = [F.load_store(app, draw=r) for r in F.DRAWS]
        thr = [r1.thresholds(st, base, "random_forest", 1)[0] for st in stores]
        for b in BUDGETS:
            pts, bss = [], []
            for r, st in enumerate(stores):
                P = r1.parts(st, base, "random_forest", 1, thr[r], b)
                S = {k: np.array([call_sums(P[c], eps[c])[k] for c in ids], float)
                     for k in ("al", "fa", "hr", "c3", "ca", "s3", "sa", "tr3")}
                pts.append({k: v.sum() for k, v in S.items()})
                bss.append({k: W @ v for k, v in S.items()})
                pts[-1]["share_ge3"] = F.five_draw([P], ids, np.ones((1, len(ids))))["share_ge3"][0]
                pts[-1]["precision"] = F.five_draw([P], ids, np.ones((1, len(ids))))["precision"][0]

            def stat(fn):
                with np.errstate(all="ignore"):
                    p = float(np.nanmean([fn(x) for x in pts]))   # a draw without a warned onset gives NaN
                with np.errstate(all="ignore"):
                    bs = np.nanmean(np.stack([fn(x) for x in bss]), axis=0)
                return p, bs
            M = {"alarms_per_hour": lambda x: x["al"] / x["hr"], "false_alarms_per_hour": lambda x: x["fa"] / x["hr"],
                 "correct3_per_hour": lambda x: x["c3"] / x["hr"], "correct_any_per_hour": lambda x: x["ca"] / x["hr"],
                 "warned3_episode_s_per_hour": lambda x: x["s3"] / x["hr"],
                 "mean_warned3_episode_s": lambda x: x["s3"] / x["c3"],
                 "warned_any_episode_s_per_hour": lambda x: x["sa"] / x["hr"]}
            row = dict(app=app, budget=b, share_ge3=float(np.mean([x["share_ge3"] for x in pts])),
                       precision=float(np.nanmean([x["precision"] for x in pts])),
                       warned3_onsets_truncated_share=float(np.sum([x["tr3"] for x in pts]) /
                                                            max(1, np.sum([x["c3"] for x in pts]))))
            B = {}
            for k, fn in M.items():
                p, bs = stat(fn)
                B[k] = (p, bs)
                row.update({k: p, f"{k}_lo": F.ci(bs)[0], f"{k}_hi": F.ci(bs)[1]})
            inputs.append(row)
            for q, f, c in itertools.product(QS, FS, CS):
                saved = (q * f * B["warned3_episode_s_per_hour"][0], q * f * B["warned3_episode_s_per_hour"][1])
                cost = (c * B["alarms_per_hour"][0], c * B["alarms_per_hour"][1])
                net_bs = saved[1] - cost[1]
                with np.errstate(all="ignore"):
                    spfa = saved[0] / B["false_alarms_per_hour"][0] if B["false_alarms_per_hour"][0] > 0 else np.nan
                grid.append(dict(app=app, budget=b, q_assumed=q, f_assumed=f, c_assumed=c,
                                 saved_s_per_hour=saved[0], cost_s_per_hour=cost[0], net_s_per_hour=saved[0] - cost[0],
                                 net_lo=F.ci(net_bs)[0], net_hi=F.ci(net_bs)[1], saved_s_per_false_alarm=spfa,
                                 net_positive=saved[0] - cost[0] > 0))
    return pd.DataFrame(inputs), pd.DataFrame(grid)


# ------------------------------------------------------------------------------------------------ Part B
def classify(fired, onsets, valid, h=1):
    """Per alarm: 'correct' (credits an onset; one-to-one as score_call), 'during degradation' or 'false', and the
    delivered warning of credited alarms."""
    used, dw = np.zeros(len(fired), bool), {}
    for t in np.sort(np.asarray(onsets, int)):
        lo, hi = Q.window_rows(int(t), h, Q.LEAD_MAX_S)
        ok = np.flatnonzero(~used & (fired >= lo) & (fired <= hi))
        if len(ok):
            used[ok[0]] = True
            dw[ok[0]] = t - fired[ok[0]] - 1 - Q.PROCESSING_S
    kind = ["correct" if used[i] else "during degradation" if not valid[s] else "false" for i, s in enumerate(fired)]
    return kind, dw


def reason(fam, x, col, Xc, s):
    def pct(v):
        return 100.0 * (v - 1.0)
    if fam == "byte rate":
        v = x[col["bytes_rel10"]]
        return (1, f"byte rate fell {abs(pct(v)):.0f}% below its 10-s median") if v < 1 else \
            (2, f"byte rate rose {pct(v):.0f}% above its 10-s median")
    if fam == "packet rate":
        v = x[col["pkts_rel10"]]
        return (3, f"packet rate fell {abs(pct(v)):.0f}% below its 10-s median") if v < 1 else \
            (4, f"packet rate rose {pct(v):.0f}% above its 10-s median")
    if fam == "packet timing":
        v = x[col["iat_mean_rel10"]]
        return 5, f"packet timing changed: mean gap {abs(pct(v)):.0f}% {'above' if v >= 1 else 'below'} its 10-s median"
    if fam == "bursts":
        v = x[col["bursts_rel10"]]
        return 6, f"burst count changed by {pct(v):+.0f}% against its 10-s median"
    if fam == "packet size":
        prev = Xc[max(0, s - 10):s, col["len_mean"]]
        med = np.median(prev) if len(prev) else np.nan
        v = x[col["len_mean"]] / med if med and np.isfinite(med) else np.nan
        return 7, (f"packet sizes changed: mean size {pct(v):+.0f}% against the previous 10 s" if np.isfinite(v)
                   else "packet sizes changed")
    return 8, "a second without downlink packets"


def part_b():
    import shap
    rows = []
    for app in ("meet", "teams"):
        Q.set_protocol(label="received", window="corrected", wmax=10, setting="ipudp")
        base, _, cids, cols = s42.load_app(app, "ipudp", F.CACHE)
        col = {c: i for i, c in enumerate(cols)}
        fam_idx = {f: [col[c] for c in fs] for f, fs in FAMILIES.items()}
        assert sorted(sum(fam_idx.values(), [])) == list(range(len(cols))), "families must cover every feature once"
        Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], 1, Q.LEAD_MAX_S) for c in cids}
        for r in F.DRAWS:
            st = F.load_store(app, draw=r)
            for k, fk in st["folds"].items():
                tr, vt = fk["tr"], fk["va"] + fk["te"]
                m = s42.rf().fit(np.concatenate([base[c]["X"][base[c]["v"]] for c in tr]),
                                 np.concatenate([Y[c][base[c]["v"]] for c in tr]))
                cuts = np.cumsum([base[c]["n"] for c in vt])[:-1]
                sc = dict(zip(vt, np.split(m.predict_proba(np.concatenate([base[c]["X"] for c in vt]))[:, 1], cuts)))
                assert all(np.array_equal(sc[c].astype(np.float32), fk["scores"][("random_forest", 1)][c])
                           for c in vt), f"{app} draw {r} fold {k}: refit differs from the score store"
                thr = fk["thr"][("random_forest", 1)]["fa10"]
                ex = shap.TreeExplainer(m)
                for c in fk["te"]:
                    s_ = fk["scores"][("random_forest", 1)][c]
                    fired = Q.alarm_list(s_, thr)
                    if not len(fired):
                        continue
                    kind, dw = classify(fired, base[c]["on"], base[c]["v"])
                    Xc = base[c]["X"]
                    sv = np.asarray(ex.shap_values(Xc[fired], check_additivity=False))
                    sv = sv[..., 1] if sv.ndim == 3 else sv
                    for i, s in enumerate(fired):
                        fsum = {f: float(sv[i, ix].sum()) for f, ix in fam_idx.items()}
                        top = max(fsum, key=fsum.get)
                        rid, text = reason(top, Xc[s], col, Xc, int(s))
                        rows.append(dict(app=app, draw=r, fold=k, call_id=c, second=int(s), kind=kind[i],
                                         delivered_warning_s=dw.get(i, np.nan), top_family=top, reason_id=rid,
                                         reason=text, **{f"shap_{f.replace(' ', '_')}": v for f, v in fsum.items()}))
            print(f"  reasons {app} draw {r} ({len(rows)} alarms so far)", flush=True)
    A = pd.DataFrame(rows)
    summ = []
    for app, g in A.groupby("app"):
        for kind, gk in list(g.groupby("kind")) + [("all", g)]:
            vc = gk.reason_id.value_counts()
            for rid in range(1, 9):
                summ.append(dict(app=app, kind=kind, reason_id=rid, label=SHORT[rid], alarms=int(vc.get(rid, 0)),
                                 share=float(vc.get(rid, 0) / len(gk))))
    stab = []
    for app, g in A.groupby("app"):
        agree_r = agree_f = pairs = 0
        multi = 0
        for _, gg in g.groupby(["call_id", "second"]):
            if gg.draw.nunique() < 2:
                continue
            multi += 1
            rr, ff = gg.reason_id.tolist(), gg.top_family.tolist()
            for i, j in itertools.combinations(range(len(rr)), 2):
                pairs += 1
                agree_r += rr[i] == rr[j]
                agree_f += ff[i] == ff[j]
        stab.append(dict(app=app, alarms=len(g), distinct_alarms=g.groupby(["call_id", "second"]).ngroups,
                         alarms_in_2plus_draws=multi, draw_pairs=pairs, same_reason=agree_r / pairs,
                         same_family=agree_f / pairs))
    return A, pd.DataFrame(summ), pd.DataFrame(stab)


def figure(G):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
    cmap = LinearSegmentedColormap.from_list("div", ["#eb6834", "#f3f2ef", "#2a78d6"])
    fig, axes = plt.subplots(2, 3, figsize=(12, 6.2), sharey=True)
    qf = list(itertools.product(QS, FS))
    for i, app in enumerate(("meet", "teams")):
        for j, c in enumerate(CS):
            ax = axes[i, j]
            g = G[(G.app == app) & (G.c_assumed == c)]
            M = np.array([[g[(g.budget == b) & (g.q_assumed == q) & (g.f_assumed == f)].net_s_per_hour.iloc[0]
                           for q, f in qf] for b in BUDGETS])
            lim = max(1e-6, np.abs(G[G.app == app].net_s_per_hour).max())
            ax.imshow(M, cmap=cmap, norm=TwoSlopeNorm(0, -lim, lim), aspect="auto")
            for (y, x), v in np.ndenumerate(M):
                ax.text(x, y, f"{v:.0f}", ha="center", va="center", fontsize=6.5, color="#1f1f1f")
            ax.set_xticks(range(len(qf)))
            ax.set_xticklabels([f"{q}\n{f}" for q, f in qf], fontsize=6.5)
            ax.set_yticks(range(len(BUDGETS)))
            ax.set_yticklabels([str(b) for b in BUDGETS])
            ax.set_title(f"{'Meet' if app == 'meet' else 'Teams'}, assumed cost c = {c} s per alarm", fontsize=9)
            if j == 0:
                ax.set_ylabel("Budget (FA/h)")
            if i == 1:
                ax.set_xlabel("assumed q (top) and f (bottom)", fontsize=8)
    fig.suptitle("Net degraded seconds saved per monitored hour under ASSUMED q, f, c (measured alarm inputs)",
                 fontsize=10)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(F.OUT / "figures" / f"fig11_costbenefit.{ext}", dpi=200,
                    **({"metadata": {"CreationDate": None}} if ext == "pdf" else {}))
    plt.close(fig)


def main():
    t0 = time.time()
    I, G = part_a()
    I.to_csv(F.OUT / "w5_costbenefit_inputs.csv", index=False)
    G.to_csv(F.OUT / "w5_costbenefit_grid.csv", index=False)
    figure(G)
    print(f"  part A done ({time.time() - t0:.0f} s)", flush=True)
    A, S, T = part_b()
    A.to_csv(F.OUT / "w5_alarm_reasons.csv", index=False)
    S.to_csv(F.OUT / "w5_reason_summary.csv", index=False)
    T.to_csv(F.OUT / "w5_reason_stability.csv", index=False)
    import shap
    F.write_meta(F.OUT / "w5_operator_value_meta.json", "W5", t0, dict(
        assumed=dict(q=QS, f=FS, c=CS), families=FAMILIES, shap_version=shap.__version__))
    pd.set_option("display.width", 250)
    print(I[[c for c in I.columns if not c.endswith(("_lo", "_hi"))]].round(3).to_string(index=False))
    print(G[(G.q_assumed == 0.5) & (G.f_assumed == 0.5)].round(2).to_string(index=False))
    print(S.pivot_table(index=["app", "kind"], columns="label", values="share").round(3).to_string())
    print(T.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
