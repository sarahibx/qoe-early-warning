"""Onset gallery: plot a fixed random sample of onsets per app under the current labels (counter_dt), with
the superseded labels and the downlink packet rate, so each onset can be checked by eye.

Per panel (window onset-15 .. onset+10 s, label shift 0 = absolute timing):
  black   current label (framesDecoded / real sample spacing; gaps = missing samples, drawn as gaps)
  grey    superseded mean-spacing counter label
  dashed  0.6 x baseline at the onset;  blue (right axis) downlink packets/s
Output: results/onset_gallery_<app>.png and results/onset_gallery_<app>.csv (the sampled onsets).

Usage: python 19_onset_gallery.py --manifest manifest.csv --cache <dir> [--n 20]
"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import qoe_common as Q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    man = Q.read_manifest(a.manifest)
    man = man[man.dataset == "in_lab"].reset_index(drop=True)
    rng = np.random.default_rng(42)
    for app in ("meet", "teams", "webex"):
        m = man[man.app == app]
        cur, _ = Q.load_all(m, a.cache, variant="down")
        old, _ = Q.load_all(m, a.cache, variant="down", labels="counter")
        oldmap = {c.call_id: c for c in old}
        allon = []
        for c in cur:
            on, _, _, bs = Q.detect_events_ext(c.fps)
            allon += [(c, int(t), float(bs[t])) for t in on]
        pick = [allon[i] for i in sorted(rng.choice(len(allon), size=min(a.n, len(allon)), replace=False))]
        fig, axes = plt.subplots(4, 5, figsize=(17, 10.5))
        rows = []
        for ax, (c, t, base) in zip(axes.flat, pick):
            lo, hi = max(0, t - 15), min(len(c.fps), t + 11)
            x = np.arange(lo, hi) - t
            ax.plot(x, c.fps[lo:hi], "k.-", lw=1.4, ms=3, label="current (real spacing)")
            if c.call_id in oldmap:
                o = oldmap[c.call_id].fps
                ax.plot(x[: len(o[lo:hi])], o[lo:hi], color="0.6", lw=1, label="mean spacing")
            ax.axhline(0.6 * base, ls="--", color="r", lw=0.8)
            ax2 = ax.twinx()
            ax2.plot(x, c.X["pkts"].to_numpy(float)[lo:hi], color="tab:blue", alpha=0.5, lw=1)
            ax2.tick_params(labelsize=6, colors="tab:blue")
            ax.axvline(0, color="r", lw=0.6)
            ax.set_title(f"{c.call_id[-22:]} t={t}", fontsize=7)
            ax.tick_params(labelsize=6)
            nan_in = int(np.isnan(c.fps[t:t + 2]).sum())
            o_here = oldmap[c.call_id].fps[t:t + 2] if c.call_id in oldmap else np.array([])
            rows.append(dict(call_id=c.call_id, t=t, baseline=base, fps_at_onset=float(c.fps[t]),
                             fps_next=float(c.fps[t + 1]) if t + 1 < len(c.fps) else np.nan,
                             zero_frames=bool(c.fps[t] == 0), meandt_fps_at_onset=float(o_here[0]) if len(o_here) else np.nan,
                             pkts_ratio=float(c.X["pkts"].iloc[t] / max(np.median(c.X["pkts"].iloc[max(0, t - 5):t]), 1e-9)),
                             nan_in_onset=nan_in))
        axes.flat[0].legend(fontsize=6, loc="lower left")
        for ax in list(axes.flat)[len(pick):]:
            ax.axis("off")
        fig.suptitle(f"{app}: {len(pick)} randomly sampled onsets of {len(allon)} (current labels; black = fps, "
                     f"grey = superseded mean-spacing label, red dashed = 0.6 x baseline, blue = downlink pkts/s)", fontsize=9)
        fig.tight_layout()
        fig.savefig(Path(a.out) / f"onset_gallery_{app}.png", dpi=110)
        pd.DataFrame(rows).to_csv(Path(a.out) / f"onset_gallery_{app}.csv", index=False)
        print(f"{app}: {len(allon)} onsets, plotted {len(pick)}")


if __name__ == "__main__":
    main()
