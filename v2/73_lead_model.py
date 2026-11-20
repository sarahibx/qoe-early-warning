"""W3 of docs/FINAL_EXPERIMENTS_PROTOCOL.md (Round 6): test the queue model of docs/W3_LEAD_MODEL.md.

MMSys (R2 drops; predictions 1 and 4): lead = quality-drop time - delay-rise time (drops with both observed);
rho = capacity after / before. Spearman(rho, lead) with a call-level bootstrap CI (B = 2000, seed 12345). Queue term
(S - 0.05) rho / (1 - rho) for S = 0.1, 0.2, 0.4 s against the measured lead; secondary with the pre-drop receive
rate R as sender rate, (S - 0.05) C2 / (R - C2) for R > C2 (drop calls re-read from the public archives, R = median
receive rate over the 5 s before the drop, as in R2); predicted against measured delay-rise time (descriptive).
vcaml (RTP-eligible calls; predictions 2 and 3): jitter-buffer delay per emitted frame (S1 series, shifted with the
label). Prediction 2: T5 departure method, lead = k_jb - k_fps, P(lead > 0) - P(lead < 0) with profile-level CI.
Prediction 3: mean jitter-buffer delay over -5..-1 (>= 3 values) in onsets warned >= 3 s (random forest, IP/UDP,
fa10, h = 1) minus missed onsets, five-draw mean; secondary: reference level (median over -15..-6, >= 5 values).

Usage (from v2/): python 73_lead_model.py
Outputs: results/final/w3_predictions.csv, w3_mmsys_drops.csv, w3_vcaml_onsets.csv, w3_event_study.csv (+ meta);
         results/final/figures/fig10_lead_model.{pdf,png}; <cache>_w3_mmsys_rate.pkl (not in git)
"""
import importlib.util
import json
import pickle
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import final_common as F
import qoe_common as Q

SLACK, D_DET = (0.1, 0.2, 0.4), 0.05
GAP, MIN_CTRL, MAXK = 5, 5, 10                     # T5 constants
LO, HI = -15, 10
REL = np.arange(LO, HI + 1)
MMSYS_URL = "https://dnschallengepublic.blob.core.windows.net/bwechallenge-2023/emulated_dataset/"


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


s1 = _load("s1", "60_receiver_stats.py")
r2 = _load("r2", "58_mmsys_observation_limit.py")


# ------------------------------------------------------------------------------------------------ MMSys
def pre_drop_rates(D):
    """Pre-drop receive rate (kbit/s) per drop: median of observation 0 over the 5 s before t0 (as R2's r0)."""
    path = Path(f"{F.CACHE}_w3_mmsys_rate.pkl")
    if path.exists():
        return pickle.loads(path.read_bytes())
    from remote_zip import list_members, read_member
    need = sorted(D.call.unique())
    infos = {}
    for i in range(3):
        url = f"{MMSYS_URL}emulated_dataset_chunk_{i}.zip"
        for m in list_members(url):
            if f"chunk_{i}/{m.filename}" in need:
                infos[f"chunk_{i}/{m.filename}"] = (url, m)

    def one(name):
        url, info = infos[name]
        d = json.loads(read_member(url, info))
        rate = np.array([o[0] for o in d["observations"]], float)
        out = {}
        for t0s in D.loc[D.call == name, "t0_s"]:
            t0 = int(round(t0s / r2.STEP))
            out[(name, t0s)] = float(np.nanmedian(rate[t0 - r2.W5:t0])) / 1e3
        return out
    R = {}
    with ThreadPoolExecutor(8) as ex:
        for o in ex.map(one, need):
            R.update(o)
    path.write_bytes(pickle.dumps(R))
    return R


def call_boot(groups, B=F.B):
    u = sorted(set(groups))
    pos = {g: i for i, g in enumerate(u)}
    rows_of = [np.flatnonzero(np.array([pos[g] for g in groups]) == i) for i in range(len(u))]
    pick = np.random.default_rng(F.cv.BOOT_SEED).integers(0, len(u), (B, len(u)))
    return [np.concatenate([rows_of[i] for i in p]) for p in pick]


def mmsys():
    D = pd.read_csv(F.OUT / "r2_mmsys" / "r2_mmsys_drops.csv")
    D = D[D.kind == "drop"].copy()
    D["rho"] = D.cap_after_kbps / D.cap_before_kbps
    qnm = D.quality_drop_censored.isna()
    counts = dict(drops=len(D), calls=D.call.nunique(), delay_rise_censored=int(D.delay_rise_censored.sum()),
                  quality_not_measurable=int(qnm.sum()),
                  quality_drop_censored=int((D.quality_drop_censored.astype(str) == "True").sum()))
    L = D[D.delay_rise.notna() & D.quality_drop.notna()].copy()
    L["lead"] = L.quality_drop - L.delay_rise
    counts.update(both_observed=len(L), both_observed_calls=L.call.nunique())
    idx = call_boot(L.call.tolist())
    rho_s = spearmanr(L.rho, L.lead).statistic
    bs = np.array([spearmanr(L.rho.to_numpy()[i], L.lead.to_numpy()[i]).statistic for i in idx])
    lo, hi = F.ci(bs)
    out = [dict(prediction="1: larger drops, shorter leads (MMSys)", statistic="Spearman(rho, lead)", value=rho_s,
                lo=lo, hi=hi, n=len(L), verdict="supported" if lo > 0 else "not supported", **counts)]
    med = float(L.lead.median())
    bmed = np.array([np.median(L.lead.to_numpy()[i]) for i in idx])
    out.append(dict(prediction="4: order of magnitude (MMSys)", statistic="measured median lead (s)", value=med,
                    lo=F.ci(bmed)[0], hi=F.ci(bmed)[1], n=len(L)))
    ok = False
    for S in SLACK:
        L[f"queue_term_{int(S * 1000)}ms"] = q = (S - D_DET) * L.rho / (1 - L.rho)
        pm = float(q.median())
        within = med / 3 <= pm <= 3 * med
        ok |= within
        out.append(dict(prediction="4: order of magnitude (MMSys)", statistic=f"predicted median queue term, S = "
                        f"{int(S * 1000)} ms (s)", value=pm, n=len(L), ratio_measured_to_predicted=med / pm,
                        within_factor_3=within))
    out.append(dict(prediction="4: order of magnitude (MMSys)", statistic="verdict",
                    verdict="supported" if ok else "not supported"))
    # secondary: sender rate = pre-drop receive rate; delay-rise time
    Rr = pre_drop_rates(D)
    L["rate_before_kbps"] = [Rr[(c, t)] for c, t in zip(L.call, L.t0_s)]
    okR = L.rate_before_kbps > L.cap_after_kbps
    for S in SLACK:
        q = (S - D_DET) * L.cap_after_kbps / (L.rate_before_kbps - L.cap_after_kbps)
        L[f"queue_term_R_{int(S * 1000)}ms"] = q.where(okR)
        out.append(dict(prediction="4: order of magnitude (MMSys), secondary", statistic=f"predicted median queue "
                        f"term with R = pre-drop receive rate, S = {int(S * 1000)} ms (s)",
                        value=float(q[okR].median()), n=int(okR.sum()), ratio_measured_to_predicted=med /
                        float(q[okR].median())))
    Dd = D[D.delay_rise.notna()]
    out.append(dict(prediction="model check (MMSys), descriptive", statistic="measured median delay-rise time (s)",
                    value=float(Dd.delay_rise.median()), n=len(Dd)))
    out.append(dict(prediction="model check (MMSys), descriptive", statistic="predicted median delay-rise time "
                    "0.05 rho / (1 - rho) (s)", value=float((D_DET * Dd.rho / (1 - Dd.rho)).median()), n=len(Dd)))
    out.append(dict(prediction="model check (MMSys), descriptive", statistic="share of drops with rho <= 0.5",
                    value=float((D.rho <= 0.5).mean()), n=len(D)))
    return out, L


# ------------------------------------------------------------------------------------------------ vcaml
def onset_rows(c, d, jb):
    """T5 departure (sustained run before the onset) for jitter-buffer delay and fps; windows -15..+10."""
    fps, on, en, bs = d["fps"], d["on"], d["en"], d["bases"]
    if len(on) == 0:
        return [], []
    ep = Q.episode_mask(fps, on, en, bs)
    n, st = len(fps), Q.PRIMARY.startup
    near = np.zeros(n, bool)
    for s in np.flatnonzero(ep):
        near[max(0, s - GAP):min(n, s + GAP + 1)] = True
    ctrl = np.zeros(n, bool)
    ctrl[st:] = True
    ctrl &= ~near & ~np.isnan(fps)
    rows, curves = [], []
    ser = {"jb": jb, "fps": fps}
    out_of, enough = {}, True
    for f, x in ser.items():
        cx = ctrl & np.isfinite(x)
        if cx.sum() < MIN_CTRL:
            enough = False
            break
        lo, hi = np.percentile(x[cx], [5, 95])
        with np.errstate(invalid="ignore"):
            out_of[f] = (x < lo) | (x > hi)
    for t in on:
        t = int(t)
        r = dict(call_id=c, t=t, profile=d["key"])
        if enough:
            for f, x in ser.items():
                k = 0
                while k < MAXK:
                    u = t - 1 - k
                    if u < st or ep[u] or np.isnan(x[u]) or not out_of[f][u]:
                        break
                    k += 1
                r[f"k_{f}"] = k
        pre = jb[max(0, t - 5):t]
        r["jb_pre5"] = float(np.nanmean(pre)) if np.isfinite(pre).sum() >= 3 else np.nan
        refw = jb[max(0, t - 15):max(0, t - 5)]
        r["jb_ref"] = float(np.nanmedian(refw)) if np.isfinite(refw).sum() >= 5 else np.nan
        rows.append(r)
        for f, x in ser.items():
            w = np.full(len(REL), np.nan)
            ix = t + REL
            okk = (ix >= 0) & (ix < n)
            w[okk] = x[ix[okk]]
            rv = w[(REL >= -15) & (REL <= -6)]
            ref = np.nanmedian(rv) if np.isfinite(rv).sum() >= 5 else np.nan
            if np.isfinite(ref) and ref > 0:
                curves.append(dict(call_id=c, t=t, signal=f, **{str(q): v / ref for q, v in zip(REL, w)}))
    return rows, curves


def wmedian(x, w):
    m = (w > 0) & np.isfinite(x)
    if not m.any():
        return np.nan
    xs, ws = x[m], w[m]
    o = np.argsort(xs, kind="stable")
    cw = np.cumsum(ws[o])
    return float(xs[o][np.searchsorted(cw, 0.5 * cw[-1])])


def vcaml():
    res, onsets, es = [], [], []
    for app in ("meet", "teams"):
        base, cids = F.load_base(app)
        R = s1.series_cache(app, cids)
        ids = sorted(cids)
        rows, curves = [], []
        for c in ids:
            jb = Q.shift_labels(R[c]["rx_jb_delay_ms"].to_numpy(float), 1)
            a, b = onset_rows(c, base[c], jb)
            rows += a
            curves += b
        O = pd.DataFrame(rows)
        O["app"] = app
        W = F.weights(len(ids))
        pos = {c: i for i, c in enumerate(ids)}
        # prediction 2
        P = O.dropna(subset=["k_jb", "k_fps"])
        x = (P.k_jb - P.k_fps).to_numpy(float)
        M = np.zeros((len(ids), len(P)))
        M[[pos[c] for c in P.call_id], np.arange(len(P))] = 1.0
        Wo = W @ M
        p, q = (x > 0).astype(float), (x < 0).astype(float)
        with np.errstate(all="ignore"):
            bd = (Wo @ p - Wo @ q) / Wo.sum(1)
            bp, bq = (Wo @ p) / Wo.sum(1), (Wo @ q) / Wo.sum(1)
        lo, hi = F.ci(bd)
        res.append(dict(prediction=f"2: jitter-buffer delay departs before the frame rate ({app})",
                        statistic="P(lead > 0) - P(lead < 0)", value=p.mean() - q.mean(), lo=lo, hi=hi, n=len(P),
                        calls=P.call_id.nunique(), share_jb_first=p.mean(), share_jb_first_lo=F.ci(bp)[0],
                        share_jb_first_hi=F.ci(bp)[1], share_fps_first=q.mean(), share_fps_first_lo=F.ci(bq)[0],
                        share_fps_first_hi=F.ci(bq)[1], share_tie=float((x == 0).mean()),
                        mean_lead=float(x.mean()), onsets_without_series=int(len(O) - len(P)),
                        verdict="supported" if lo > 0 else "contradicted" if hi < 0 else "not supported"))
        # prediction 3: warned >= 3 s per onset and draw
        for col, label in (("jb_pre5", "primary: mean over -5..-1"), ("jb_ref", "secondary: median over -15..-6")):
            pts, bss, nw, nm = [], [], [], []
            for r in F.DRAWS:
                parts = F.parts_for(F.load_store(app, draw=r), base, "random_forest", 1, "fa10")
                w3 = {}
                for c in ids:
                    pc = parts[c]
                    for t, ld in zip(pc["onsets"], pc["onset_leads"]):
                        w3[(c, t)] = ld is not None and ld - 1 - Q.PROCESSING_S >= 3
                O[f"warned3_d{r}"] = [w3[(c, t)] for c, t in zip(O.call_id, O.t)]
                G = O[O[col].notna()]
                xv, wv = G[col].to_numpy(float), G[f"warned3_d{r}"].to_numpy(float)
                Mg = np.zeros((len(ids), len(G)))
                Mg[[pos[c] for c in G.call_id], np.arange(len(G))] = 1.0
                Wg = W @ Mg
                pts.append(xv[wv == 1].mean() - xv[wv == 0].mean() if wv.any() and (1 - wv).any() else np.nan)
                with np.errstate(all="ignore"):
                    bss.append((Wg @ (xv * wv)) / (Wg @ wv) - (Wg @ (xv * (1 - wv))) / (Wg @ (1 - wv)))
                nw.append(int(wv.sum()))
                nm.append(int((1 - wv).sum()))
            bm = np.nanmean(np.stack(bss), axis=0)
            lo, hi = F.ci(bm)
            G = O[O[col].notna()]
            res.append(dict(prediction=f"3: more jitter-buffer delay, more often warned ({app})",
                            statistic=f"warned - missed, jitter-buffer delay (ms), {label}", value=float(np.mean(pts)),
                            lo=lo, hi=hi, n=len(G), calls=G.call_id.nunique(), warned_per_draw=float(np.mean(nw)),
                            missed_per_draw=float(np.mean(nm)), mean_jb_all=float(G[col].mean()),
                            verdict=("supported" if lo > 0 else "contradicted" if hi < 0 else "not supported")
                            if col == "jb_pre5" else "secondary"))
        onsets.append(O)
        # event study
        C = pd.DataFrame(curves)
        for sig in ("jb", "fps"):
            g = C[C.signal == sig]
            if g.empty:
                continue
            Mg = np.zeros((len(ids), len(g)))
            Mg[[pos[c] for c in g.call_id], np.arange(len(g))] = 1.0
            Wg = W @ Mg
            for q_ in REL:
                v = g[str(q_)].to_numpy(float)
                med = float(np.nanmedian(v)) if np.isfinite(v).any() else np.nan
                bmeds = np.array([wmedian(v, w) for w in Wg])
                es.append(dict(app=app, signal=sig, rel_s=int(q_), median_ratio=med, lo=F.ci(bmeds)[0],
                               hi=F.ci(bmeds)[1], onsets=int(np.isfinite(v).sum())))
        print(f"  {app} done", flush=True)
    return res, pd.concat(onsets), pd.DataFrame(es)


def figure(L, E):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.7))
    ax = axes[0]
    ax.scatter(L.rho, L.lead, s=14, color="#2a78d6", alpha=0.7, lw=0, label="measured drops")
    rr = np.linspace(0.01, 0.5, 100)
    for S, c in zip(SLACK, ("#1baf7a", "#eda100", "#eb6834")):
        ax.plot(rr, (S - D_DET) * rr / (1 - rr), color=c, lw=2, label=f"queue term, S = {int(S * 1000)} ms")
    ax.axhline(L.lead.median(), color="#8a8984", lw=1, ls="--", label="measured median")
    ax.set_xlabel("Drop ratio ρ = C2 / C1")
    ax.set_ylabel("Quality drop − delay rise (s)")
    ax.set_title("MMSys 2024 emulated calls")
    ax.legend(frameon=False, fontsize=7)
    for ax, app in zip(axes[1:], ("meet", "teams")):
        for sig, c, lab in (("fps", "#2a78d6", "received frame rate"), ("jb", "#eb6834", "jitter-buffer delay")):
            g = E[(E.app == app) & (E.signal == sig)].sort_values("rel_s")
            ax.plot(g.rel_s, g.median_ratio, color=c, lw=2, label=lab)
            ax.fill_between(g.rel_s, g.lo, g.hi, color=c, alpha=0.18, lw=0)
        ax.axvline(0, color="#8a8984", lw=1)
        ax.axhline(1, color="#8a8984", lw=0.8, ls=":")
        ax.set_title({"meet": "Meet (vcaml)", "teams": "Teams (vcaml)"}[app])
        ax.set_xlabel("Seconds from onset")
        ax.set_ylabel("Median of value / reference")
        ax.legend(frameon=False, fontsize=7)
    for ax in axes:
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(F.OUT / "figures" / f"fig10_lead_model.{ext}", dpi=200,
                    **({"metadata": {"CreationDate": None}} if ext == "pdf" else {}))
    plt.close(fig)


def main():
    t0 = time.time()
    res_m, L = mmsys()
    print(f"  MMSys done ({time.time() - t0:.0f} s)", flush=True)
    res_v, O, E = vcaml()
    T = pd.DataFrame(res_m + res_v)
    T.to_csv(F.OUT / "w3_predictions.csv", index=False)
    L.to_csv(F.OUT / "w3_mmsys_drops.csv", index=False)
    O.to_csv(F.OUT / "w3_vcaml_onsets.csv", index=False)
    E.to_csv(F.OUT / "w3_event_study.csv", index=False)
    F.write_meta(F.OUT / "w3_predictions_meta.json", "W3", t0, dict(slack_s=SLACK, detection_s=D_DET,
                                                                    model="docs/W3_LEAD_MODEL.md"))
    figure(L, E)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 90)
    print(T[["prediction", "statistic", "value", "lo", "hi", "n", "verdict"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
