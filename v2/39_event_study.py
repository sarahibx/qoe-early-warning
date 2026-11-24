"""Event study around onsets (docs/NEXT_STEPS_PLAN.md, Tier 1 item 5; exploratory, extends H1 in time):
how early do downlink features depart from their normal level before an onset?

No model. IP/UDP setting, received label, shift +1, RTP-eligible calls, Meet and Teams (Webex: < 20 calls with an
onset, left out). Definitions (fixed before any result of this analysis was seen):
  * normal level of a call = its control rows as in H1 (30_h1_timing.py, deviation 2): after the startup, labelled,
    at least 5 s from every episode second; a call needs >= 5 control rows and a non-zero control std.
  * for onset t and offset tau in [-10, +5]: z = (x[t + tau] - control mean) / control std of the call. Rows before
    the startup or inside an earlier episode are left out (NaN).
  * per call: mean over its onsets per tau; per app: mean over calls, call-level bootstrap CI (B = 1000, seed 12345).
  * reference panel: received fps / onset baseline (the label itself, not standardised).
  * earliest sustained departure: the earliest tau <= -1 from which the CI excludes 0 at every offset up to -1.
Outputs: results/main/event_study.csv, event_study_calls.csv, event_study.png, event_study_meta.json

Usage (from v2/): python 39_event_study.py --manifest ../manifest.csv --cache <dir>
"""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import cv_helpers as H
import qoe_common as Q

cv = H.cv
D = Path("results/main")
TAUS = np.arange(-10, 6)
GAP, MIN_CTRL = 5, 5
FEATURES = {"pkts": "packets / s", "bytes": "bytes / s", "iat_std": "inter-arrival std", "len_mean": "mean packet size",
            "bursts": "bursts / s"}
COLORS = {"meet": "#2a78d6", "teams": "#eb6834"}          # default categorical slots 1, 2 (validated pair)
NAMES = {"meet": "Meet", "teams": "Teams"}


def call_rows(c):
    fps = Q.shift_labels(c.fps, 1)
    on, en, _, bs = Q.detect_events_ext(fps)
    if len(on) == 0:
        return None
    ep = Q.episode_mask(fps, on, en, bs)
    n, st = len(fps), Q.PRIMARY.startup
    near = np.zeros(n, bool)
    for s in np.flatnonzero(ep):
        near[max(0, s - GAP):min(n, s + GAP + 1)] = True
    ctrl = np.zeros(n, bool)
    ctrl[st:] = True
    ctrl &= ~near & ~np.isnan(fps)
    if ctrl.sum() < MIN_CTRL:
        return None
    out = {}
    for f in FEATURES:
        x = c.X[f].to_numpy(float)
        mu, sd = x[ctrl].mean(), x[ctrl].std()
        if not sd > 0:
            return None
        Z = np.full((len(on), len(TAUS)), np.nan)
        for i, t in enumerate(on):
            for j, tau in enumerate(TAUS):
                s = t + tau
                if s < st or s >= n or (tau < 0 and ep[s]):
                    continue
                Z[i, j] = (x[s] - mu) / sd
        out[f] = np.nanmean(Z, axis=0) if np.isfinite(Z).any() else np.full(len(TAUS), np.nan)
    R = np.full((len(on), len(TAUS)), np.nan)
    for i, t in enumerate(on):
        for j, tau in enumerate(TAUS):
            s = t + tau
            if st <= s < n and not (tau < 0 and ep[s]):
                R[i, j] = fps[s] / bs[t]
    out["fps_ratio"] = np.nanmean(R, axis=0)
    return out, len(on)


def main():
    global D
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--out", default="results/main", help="output folder (results/final for the B = 2000 redraw, T5)")
    a = ap.parse_args()
    D = Path(a.out)
    D.mkdir(parents=True, exist_ok=True)
    Q.set_protocol(label="received", window="corrected", setting="ipudp")
    el = pd.read_csv(Path(__file__).with_name("results") / "rtp" / "rtp_calls.csv")
    ok = set(el.loc[el["eligible"].astype(str) == "True", "call_id"])
    man = Q.read_manifest(a.manifest)
    rows, crow, res = [], [], {}
    for app in ("meet", "teams"):
        m = man[(man.app == app) & (man.dataset == "in_lab")].reset_index(drop=True)
        calls, _ = Q.load_all(m, a.cache, variant="down", setting="ipudp")
        per = {}
        for c in sorted([c for c in calls if c.call_id in ok], key=lambda c: c.call_id):
            r = call_rows(c)
            if r is not None:
                per[c.call_id] = r[0]
                crow.append(dict(app=app, call_id=c.call_id, onsets=r[1]))
        ids = sorted(per)
        W = cv.boot_weights(ids, a.boot)
        res[app] = {}
        for f in list(FEATURES) + ["fps_ratio"]:
            M = np.stack([per[c][f] for c in ids])                     # calls x taus
            fin = np.isfinite(M)
            Mz = np.where(fin, M, 0.0)
            with np.errstate(all="ignore"):
                pt = Mz.sum(0) / fin.sum(0)
                bs = (W @ Mz) / (W @ fin.astype(float))
            lo, hi = np.nanpercentile(bs, 2.5, axis=0), np.nanpercentile(bs, 97.5, axis=0)
            res[app][f] = (pt, lo, hi)
            sus = np.nan
            if f != "fps_ratio":
                pre = [j for j, t in enumerate(TAUS) if t <= -1]
                excl = [(lo[j] > 0 or hi[j] < 0) for j in pre]
                k = len(pre)
                while k > 0 and excl[k - 1]:
                    k -= 1
                sus = int(TAUS[pre[k]]) if k < len(pre) else np.nan
            for j, tau in enumerate(TAUS):
                rows.append(dict(app=app, feature=f, tau=int(tau), mean=pt[j], lo=lo[j], hi=hi[j],
                                 calls=int(fin[:, j].sum()), earliest_sustained_departure=sus))
        print(f"{app}: {len(ids)} calls with an onset and a usable control period", flush=True)
    T = pd.DataFrame(rows)
    T.to_csv(D / "event_study.csv", index=False)
    pd.DataFrame(crow).to_csv(D / "event_study_calls.csv", index=False)
    plot(res)
    (D / "event_study_meta.json").write_text(json.dumps(Q.provenance(dict(
        args=vars(a), taus=[int(t) for t in TAUS], control_gap=GAP, min_control_rows=MIN_CTRL,
        features=list(FEATURES), exploratory=True)), indent=2, default=str))
    print(T.drop_duplicates(["app", "feature"])[["app", "feature", "earliest_sustained_departure"]].to_string(index=False))


def plot(res):
    ink, ink2, grid = "#0b0b0b", "#52514e", "#e4e3df"
    panels = [("fps_ratio", "received fps / baseline")] + list(FEATURES.items())
    fig, axes = plt.subplots(2, 3, figsize=(10.5, 5.6), sharex=True)
    fig.patch.set_facecolor("#fcfcfb")
    for ax, (f, title) in zip(axes.flat, panels):
        ax.set_facecolor("#fcfcfb")
        for app in ("meet", "teams"):
            pt, lo, hi = res[app][f]
            ax.fill_between(TAUS, lo, hi, color=COLORS[app], alpha=0.15, linewidth=0)
            ax.plot(TAUS, pt, color=COLORS[app], linewidth=2, marker="o", markersize=3.5, label=NAMES[app])
        ax.axhline(1.0 if f == "fps_ratio" else 0.0, color=ink2, linewidth=0.8)
        if f == "fps_ratio":
            ax.axhline(0.6, color=ink2, linewidth=0.8, linestyle=":")
            ax.text(5, 0.62, "onset threshold 0.6", ha="right", va="bottom", fontsize=7.5, color=ink2)
        ax.axvline(0, color=ink2, linewidth=0.8, linestyle="--")
        ax.set_title(title if f == "fps_ratio" else f"{title} (z vs normal)", fontsize=9.5, color=ink, loc="left")
        ax.grid(axis="y", color=grid, linewidth=0.6)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        for sp in ("left", "bottom"):
            ax.spines[sp].set_color(grid)
        ax.tick_params(colors=ink2, labelsize=8)
    for ax in axes[1]:
        ax.set_xlabel("seconds relative to onset", fontsize=8.5, color=ink2)
    ax0 = axes[0, 0]
    for app in ("meet", "teams"):                                     # direct labels at the left end
        ax0.annotate(NAMES[app], (TAUS[0], res[app]["fps_ratio"][0][0]), xytext=(2, 6 if app == "meet" else -11),
                     textcoords="offset points", fontsize=8, color=ink)
    fig.legend(*ax0.get_legend_handles_labels(), loc="upper right", ncol=2, frameon=False, fontsize=8.5)
    fig.suptitle("Downlink features around a frame-rate onset (mean over calls, 95% CI)", x=0.01, ha="left",
                 fontsize=11, color=ink)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(D / "event_study.png", dpi=180, facecolor=fig.get_facecolor())


if __name__ == "__main__":
    main()
