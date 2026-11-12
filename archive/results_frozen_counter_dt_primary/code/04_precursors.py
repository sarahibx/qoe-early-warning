"""Item 5 -- what does traffic look like in the 10 s before a degradation onset?

For every onset t, take seconds t-10 .. t-1 of the packet rate (all UDP packets; see note on direction in FINAL_REPORT section 6), byte rate and mean
inter-arrival time, normalise by the window's own first-5-second median, and average over events.
Controls are drawn from ALL calls of the app (not only calls that contain an onset), matched on time
since call start: for an event window ending at second t, a control window ends at a second e with
|e - t| <= --match-tol, has every second valid (no startup, label present, not inside a degraded episode
up to recovery), and has no onset in [e-10, e+L]. Controls are sampled without replacement.
Shaded band = 95% bootstrap CI over windows (windows from one call are not independent, so treat
the band as optimistic). Writes precursors_<app>.png/.pdf and precursors_<app>_means.csv.

Usage: python 04_precursors.py --manifest manifest.csv --app meet --out results/
"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import qoe_common as Q

W = 10
SERIES = [("pkts", "packet rate (pkts/s)"), ("iat_mean", "mean inter-arrival time (s)"),
          ("bytes", "byte rate (B/s)")]


def norm_window(x):
    base = np.median(x[:5])
    return x / base if base > 0 else None


def boot_ci(M, rng, n=1000):
    idx = rng.integers(0, len(M), (n, len(M)))
    means = np.array([M[i].mean(0) for i in idx])
    return np.percentile(means, [2.5, 97.5], axis=0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--app", default=None)
    ap.add_argument("--dataset", default=None, help="restrict to in_lab or real_world")
    ap.add_argument("--out", default="results")
    ap.add_argument("--cache", default="cache")
    ap.add_argument("--controls-per-event", type=int, default=5)
    Q.add_variant_args(ap)
    ap.add_argument("--match-tol", type=int, default=2, help="max |control end - event end| in seconds since call start")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(0)

    man = Q.read_manifest(a.manifest)
    if a.dataset:
        man = man[man.dataset == a.dataset]
    if a.app:
        man = man[man.app == a.app]
    calls, fails = Q.load_all(man, a.cache, variant=a.variant)
    if fails:
        print(f"!! {len(fails)} calls failed to load; first: {fails[0]}")
    if a.dataset:
        calls = [c for c in calls if c.dataset == a.dataset]
    if a.app is None:
        cnt = {}
        for c in calls:
            cnt[c.app] = cnt.get(c.app, 0) + len(Q.detect_events(c.fps)[0])
        a.app = max(cnt, key=cnt.get)
        print(f"--app not given: using '{a.app}'")
    calls = [c for c in calls if c.app == a.app]

    ev_w = {k: [] for k, _ in SERIES}
    ct_w = {k: [] for k, _ in SERIES}
    prep, ev_ends, pool = [], [], {}
    for ci_, c in enumerate(calls):
        fps = Q.shift_labels(c.fps, a.label_shift)
        on, en, _, bs = Q.detect_events_ext(fps)
        v = Q.valid_mask_recover(fps, on, en, bs)
        n = len(c.fps)
        prep.append((c, on, v))
        for t in on:                                       # event windows
            if t - W >= 0 and v[t - W:t].all():
                ws = {k: norm_window(c.X[k].to_numpy(float)[t - W:t]) for k, _ in SERIES}
                if all(x is not None for x in ws.values()):
                    for k in ws:
                        ev_w[k].append(ws[k])
                    ev_ends.append(t)
        for e in range(W, n - Q.LEAD_MAX_S):               # candidate controls from every call
            if v[e - W:e].all() and not np.any((on >= e - W) & (on <= e + Q.LEAD_MAX_S)):
                pool.setdefault(e, []).append(ci_)
    used, short = set(), 0
    n_ctl_calls = set()
    for t in ev_ends:                                      # matched on time since call start
        cand = [(e, ci_) for e in range(t - a.match_tol, t + a.match_tol + 1) for ci_ in pool.get(e, [])
                if (e, ci_) not in used]
        take = min(len(cand), a.controls_per_event)
        short += a.controls_per_event - take
        for j in rng.choice(len(cand), size=take, replace=False) if take else []:
            e, ci_ = cand[j]
            used.add((e, ci_))
            c = prep[ci_][0]
            ws = {k: norm_window(c.X[k].to_numpy(float)[e - W:e]) for k, _ in SERIES}
            if all(x is not None for x in ws.values()):
                for k in ws:
                    ct_w[k].append(ws[k])
                n_ctl_calls.add(ci_)
    n_ev_calls = sum(1 for c, on, v in prep if len(on))
    print(f"{a.app}: controls from {len(n_ctl_calls)} calls ({sum(1 for i in n_ctl_calls if len(prep[i][1]) == 0)} "
          f"with no onset); {short} requested controls unavailable; {n_ev_calls} calls have an onset")

    n_ev, n_ct = len(ev_w["pkts"]), len(ct_w["pkts"])
    print(f"{a.app}: {n_ev} event windows, {n_ct} control windows")
    if n_ev < 5 or n_ct < 5:
        print("!! too few windows for a meaningful plot (need >= 5 of each); nothing written.")
        return

    fig, axes = plt.subplots(1, len(SERIES), figsize=(10.5, 2.7), sharex=True)
    xs = np.arange(-W, 0)
    for ax, (k, lab) in zip(axes, SERIES):
        for data, name, style, col in ((ev_w[k], f"before onset (n={n_ev})", "-", "tab:red"),
                                       (ct_w[k], f"time-matched control (n={n_ct})", "--", "tab:gray")):
            M = np.array(data)
            lo, hi = boot_ci(M, rng)
            ax.plot(xs, M.mean(0), style, color=col, label=name)
            ax.fill_between(xs, lo, hi, color=col, alpha=0.2)
        ax.axhline(1.0, color="k", lw=0.5)
        ax.set_title(lab, fontsize=8)
        ax.set_xlabel("seconds before onset", fontsize=8)
        ax.tick_params(labelsize=7)
    axes[0].set_ylabel("relative to window start", fontsize=8)
    axes[0].legend(fontsize=6, loc="best")
    fig.suptitle(f"Traffic before frame-rate degradation onsets ({a.app}, all UDP packets, both directions)", fontsize=9)
    fig.tight_layout()
    fig.savefig(out / f"precursors_{a.app}.pdf")
    fig.savefig(out / f"precursors_{a.app}.png", dpi=200)
    fig.savefig(out / "precursors.pdf")          # generic name used by the report template
    rows = []
    for k, _ in SERIES:
        for name, data in (("event", ev_w[k]), ("control", ct_w[k])):
            M = np.array(data)
            for x_, m_ in zip(xs, M.mean(0)):
                rows.append(dict(series=k, kind=name, sec=int(x_), mean=float(m_), n=len(M)))
    import pandas as pd
    pd.DataFrame(rows).to_csv(out / f"precursors_{a.app}_means.csv", index=False)
    print(f"wrote precursors_{a.app}.pdf/.png and _means.csv")


if __name__ == "__main__":
    main()
