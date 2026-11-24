"""S2 of docs/FINAL_EXPERIMENTS_PROTOCOL.md (Round 3): the applications' own adaptation around frame-rate onsets.

Signals (receiver view of the remote sender, receiver_stats.py, shifted with the label like the onsets): received bit
rate, frame height, bytes per received frame, QP per decoded frame, received frame rate (the label). Every onset of the
RTP-eligible Meet and Teams calls; seconds -15 .. +10 (truncated at call edges); reference = median over -15 .. -6
(>= 5 values present, else the onset is skipped for that signal).
Registered tests per onset: (a) min frame height over -5 .. -1 below the reference; (b) mean bit rate over -3 .. -1
<= 70% of the reference; (c) frame height over 0 .. +2 never below the reference (all three seconds present).
Shares with profile-level bootstrap CIs (B = 2000, seed 12345); Meet - Teams resamples the impairment profiles shared by
both applications together. Secondary: split by the T4 abrupt (no visible decline, D = 0) / gradual classification;
median time of the first frame-height drop below the reference within -15 .. +10.

Usage (from v2/): python 61_adaptation_event_study.py
Outputs: results/final/s2_adaptation_tests.csv, s2_adaptation_curves.csv, s2_adaptation_onsets.csv (+ meta);
the figure (fig7_adaptation) is drawn by 59_figures.py
"""
import importlib.util
import time
from pathlib import Path

import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q

_spec = importlib.util.spec_from_file_location("s1", Path(__file__).with_name("60_receiver_stats.py"))
s1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s1)

APPS = ("meet", "teams")
SIGNALS = {"fps": "received frame rate", "rx_bitrate": "received bit rate", "rx_frame_height": "frame height",
           "rx_frame_bytes": "bytes per frame", "rx_qp": "QP per frame"}
LO, HI = -15, 10
REL = np.arange(LO, HI + 1)


def windows():
    rows, curves = [], []
    t4 = pd.read_csv(F.OUT / "t4_decline_onsets.csv")
    D_of = {(r.call_id, int(r.t)): int(r.D) for r in t4.itertuples()}
    for app in APPS:
        base, cids = F.load_base(app)
        R = s1.series_cache(app, cids)
        for c in sorted(cids):
            n = base[c]["n"]
            sig = {"fps": base[c]["fps"]}
            for k in SIGNALS:
                if k != "fps":
                    sig[k] = Q.shift_labels(R[c][k].to_numpy(float), 1)
            for t in base[c]["on"]:
                t = int(t)
                row = dict(app=app, call_id=c, profile=base[c]["key"], t=t, D=D_of.get((c, t), np.nan))
                for k, x in sig.items():
                    w = np.full(len(REL), np.nan)
                    idx = t + REL
                    ok = (idx >= 0) & (idx < n)
                    w[ok] = x[idx[ok]]
                    ref_vals = w[(REL >= -15) & (REL <= -6)]
                    ref = np.nanmedian(ref_vals) if np.isfinite(ref_vals).sum() >= 5 else np.nan
                    row[f"{k}_ref"] = ref
                    if np.isfinite(ref) and ref > 0:
                        curves.append(dict(app=app, call_id=c, profile=base[c]["key"], t=t, signal=k,
                                           **{str(r): v / ref for r, v in zip(REL, w)}))
                    if k == "rx_frame_height" and np.isfinite(ref):
                        pre = w[(REL >= -5) & (REL <= -1)]
                        post = w[(REL >= 0) & (REL <= 2)]
                        row["a_res_lowered_before"] = bool(np.nanmin(pre) < ref) if np.isfinite(pre).any() else np.nan
                        row["c_res_held_through"] = bool((post >= ref).all()) if np.isfinite(post).all() else np.nan
                        drop = np.flatnonzero(np.nan_to_num(w, nan=np.inf) < ref)
                        row["first_res_drop_s"] = float(REL[drop[0]]) if len(drop) else np.nan
                    if k == "rx_bitrate" and np.isfinite(ref):
                        pre = w[(REL >= -3) & (REL <= -1)]
                        row["b_bitrate_lowered_before"] = bool(np.nanmean(pre) <= 0.7 * ref) \
                            if np.isfinite(pre).any() else np.nan
                rows.append(row)
    return pd.DataFrame(rows), pd.DataFrame(curves)


def profile_weights(profiles, B=F.B):
    """Bootstrap counts per profile (seed 12345), profiles sorted."""
    u = sorted(set(profiles))
    Rg = np.random.default_rng(F.cv.BOOT_SEED).integers(0, len(u), (B, len(u)))
    return u, np.stack([np.bincount(r, minlength=len(u)) for r in Rg]).astype(float)


def shares(O, test, u, W):
    pos = {p: i for i, p in enumerate(u)}
    out = {}
    for app in APPS:
        g = O[(O.app == app) & O[test].notna()]
        x = g[test].astype(float).to_numpy()
        idx = g.profile.map(pos).to_numpy()
        num = W[:, idx] @ x
        den = W[:, idx].sum(1)
        with np.errstate(all="ignore"):
            out[app] = (float(x.mean()) if len(x) else np.nan, num / den, len(x), g.call_id.nunique())
    return out


def main():
    t0 = time.time()
    O, C = windows()
    O.to_csv(F.OUT / "s2_adaptation_onsets.csv", index=False)
    u, W = profile_weights(O.profile)
    rows = []
    tests = {"a_res_lowered_before": "(a) frame height lowered in -5..-1",
             "b_bitrate_lowered_before": "(b) bit rate <= 70% of reference in -3..-1",
             "c_res_held_through": "(c) frame height held through 0..+2"}
    for subset, mask in (("all onsets", np.ones(len(O), bool)), ("abrupt (D = 0)", O.D == 0),
                         ("gradual (D >= 1)", O.D >= 1)):
        for test, label in tests.items():
            S = shares(O[mask], test, u, W)
            row = dict(subset=subset, test=label)
            for app in APPS:
                p, bs, n_on, n_calls = S[app]
                lo, hi = F.ci(bs)
                row.update({f"{app}_share": p, f"{app}_lo": lo, f"{app}_hi": hi, f"{app}_onsets": n_on,
                            f"{app}_calls": n_calls})
            lo, hi = F.ci(S["meet"][1] - S["teams"][1])
            row.update(meet_minus_teams=S["meet"][0] - S["teams"][0], diff_lo=lo, diff_hi=hi)
            rows.append(row)
    T = pd.DataFrame(rows)
    T.to_csv(F.OUT / "s2_adaptation_tests.csv", index=False)
    # median curves with call-level (= profile-level within an application) bootstrap bands
    cur = []
    for (app, k), g in C.groupby(["app", "signal"]):
        M = g[[str(r) for r in REL]].to_numpy(float)
        calls = g.call_id.to_numpy()
        uc = np.unique(calls)
        Wc = F.weights(len(uc))
        rowidx = [np.flatnonzero(calls == c) for c in uc]
        med = np.nanmedian(M, axis=0)
        bs = []
        for w in Wc:
            take = np.concatenate([np.repeat(rowidx[i], int(w[i])) for i in np.flatnonzero(w)])
            bs.append(np.nanmedian(M[take], axis=0))
        bs = np.array(bs)
        for j, r in enumerate(REL):
            lo, hi = np.nanpercentile(bs[:, j], [2.5, 97.5])
            cur.append(dict(app=app, signal=k, rel_s=int(r), median=med[j], lo=lo, hi=hi,
                            onsets=int(np.isfinite(M[:, j]).sum())))
        if k == "rx_frame_height":                      # share of onsets below their reference resolution
            B = np.where(np.isfinite(M), (M < 1).astype(float), np.nan)
            sh = np.nanmean(B, axis=0)
            bs = np.array([np.nanmean(B[np.concatenate([np.repeat(rowidx[i], int(w[i])) for i in np.flatnonzero(w)])],
                                      axis=0) for w in Wc])
            for j, r in enumerate(REL):
                lo, hi = np.nanpercentile(bs[:, j], [2.5, 97.5])
                cur.append(dict(app=app, signal="share_height_below_ref", rel_s=int(r), median=sh[j], lo=lo, hi=hi,
                                onsets=int(np.isfinite(B[:, j]).sum())))
    CU = pd.DataFrame(cur)
    CU.to_csv(F.OUT / "s2_adaptation_curves.csv", index=False)
    med_drop = O.groupby("app").first_res_drop_s.median()
    share_drop = O.groupby("app").first_res_drop_s.apply(lambda s: s.notna().mean())
    F.write_meta(F.OUT / "s2_adaptation_meta.json", "S2", t0, dict(
        window=[LO, HI], reference="median -15..-6 (>= 5 values)",
        first_res_drop_median_s=med_drop.to_dict(), share_onsets_with_res_drop=share_drop.to_dict()))
    pd.set_option("display.width", 250)
    print(T.round(3).to_string(index=False))
    print("median first frame-height drop (s rel. onset):", med_drop.to_dict(), "share with a drop:",
          share_drop.round(3).to_dict())
    print(CU[CU.rel_s.isin([-10, -5, -3, -2, -1, 0, 1, 2, 5])].pivot_table(index=["app", "signal"], columns="rel_s",
                                                                          values="median").round(2).to_string())


if __name__ == "__main__":
    main()
