"""Round 7, paper: the paper's figures as vector PDFs sized for IEEE columns (3.5 in one column, 7.16 in two columns),
all text >= 8 pt, colour-blind-safe colours that stay distinct in grayscale (markers, line styles and hatching carry
the identity too). Reads the result CSVs only; results/final/figures/ is not touched.

Usage (from v2/): python 81_paper_figures.py   -> ../paper/figures/fig{1..5}_*.pdf (+ preview PNGs, not in git)
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

FN = Path("results/final")
OUT = Path("../paper/figures")
PREV = OUT / "preview"
ONE, TWO = 3.5, 7.16
FS = 8
plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"], "mathtext.fontset": "stix",
    "font.size": FS, "axes.titlesize": FS, "axes.labelsize": FS, "xtick.labelsize": FS, "ytick.labelsize": FS,
    "legend.fontsize": FS, "pdf.fonttype": 42, "ps.fonttype": 42, "axes.linewidth": 0.6,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False, "savefig.dpi": 300})
# Okabe-Ito blue and vermillion; black and grey for baselines
MEET, TEAMS, INK, GREY = "#0072B2", "#D55E00", "#000000", "#7a7a7a"
APP = {"meet": (MEET, "o", "-", "Meet"), "teams": (TEAMS, "s", "--", "Teams")}


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    PREV.mkdir(exist_ok=True)
    fig.savefig(OUT / f"{name}.pdf", metadata={"CreationDate": None})
    fig.savefig(PREV / f"{name}.png", dpi=200)
    fig.savefig(PREV / f"{name}_gray.png", dpi=200)
    plt.close(fig)
    from PIL import Image
    Image.open(PREV / f"{name}_gray.png").convert("L").save(PREV / f"{name}_gray.png")


# ------------------------------------------------------------------------------------------------ Fig. 1
def fig_observer():
    fig = plt.figure(figsize=(ONE, 1.95))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5.6)
    ax.axis("off")
    for x, lab in ((0.1, "Sender"), (7.9, "Receiver")):
        ax.add_patch(FancyBboxPatch((x, 4.35), 2.0, 0.9, boxstyle="round,pad=0.04", fc="white", ec=INK, lw=0.7))
        ax.text(x + 1.0, 4.8, lab, ha="center", va="center")
    ax.annotate("", (7.85, 4.8), (2.15, 4.8), arrowprops=dict(arrowstyle="-|>", lw=0.8, color=INK))
    ax.text(5.0, 5.0, "SRTP over UDP/IP", ha="center", va="bottom")
    ax.plot([5.0, 5.0], [4.8, 4.25], color=INK, lw=0.7)
    ax.add_patch(FancyBboxPatch((0.6, 3.05), 8.8, 1.15, boxstyle="round,pad=0.04", fc="#eeeeee", ec=INK, lw=0.7))
    ax.text(5.0, 3.88, "IP/UDP observer: packet sizes and arrival times", ha="center", va="center")
    ax.text(5.0, 3.36, "RTP observer: the same plus RTP header fields", ha="center", va="center")
    # timeline, u = drawing units per second; alarm row s = [s, s+1), credited onsets t in [s+h+1, s+11]
    u, x0, h, dt = 0.62, 0.8, 1, 8
    y = 1.55
    ax.annotate("", (9.9, y), (0.2, y), arrowprops=dict(arrowstyle="-|>", lw=0.7, color=INK))
    ax.text(9.9, y - 0.3, "time", ha="right", va="top")
    a, b = x0 + (h + 1) * u, x0 + 11 * u
    ax.add_patch(plt.Rectangle((a, y - 0.16), b - a, 0.32, fc="#d0d0d0", ec="none"))
    ax.text((a + b) / 2, y + 0.24, "credit window, Eq. (2)", ha="center", va="bottom")
    ax.plot([x0, x0 + u], [y, y], color=INK, lw=2.4, solid_capstyle="butt")
    ax.text(x0 + u / 2, y - 0.3, r"row $s$", ha="center", va="top")
    t = x0 + dt * u
    ax.plot([t, t], [y - 0.32, y + 0.32], color=TEAMS, lw=1.6)
    ax.text(t, y - 0.3, r"onset $t$", ha="center", va="top")
    ax.plot([x0 + u, x0 + u], [0.45, y], color=GREY, lw=0.6, ls=":")
    ax.add_patch(FancyArrowPatch((x0 + u, 0.45), (t, 0.45), arrowstyle="<|-|>", mutation_scale=6, lw=0.7,
                                 color=INK))
    ax.text((x0 + u + t) / 2, 0.52, r"lead time $\ell$, Eq. (3)", ha="center", va="bottom")
    save(fig, "fig1_observer")


# ------------------------------------------------------------------------------------------------ Fig. 2
def fig_operating_curve():
    R1 = pd.read_csv(FN / "r1_operating_curve.csv")
    R1 = R1[(R1.h == 1) & (R1.setting == "ipudp")]
    fig, axes = plt.subplots(1, 2, figsize=(ONE, 2.05), sharey=True)
    meths = [("random_forest", "IP/UDP observer", None, "-", "o"), ("traffic_change", "byte-rate rule", INK, "-.", "^"),
             ("random", "random alarms", GREY, ":", "v")]
    for ax, app in zip(axes, ("meet", "teams")):
        col = APP[app][0]
        for m, lab, c, ls, mk in meths:
            g = R1[(R1.app == app) & (R1.method == m)].sort_values("fa_per_hour").drop_duplicates("fa_per_hour")
            c = col if c is None else c
            if m == "random_forest":
                ax.fill_between(g.fa_per_hour, 100 * g.share_ge3_lo, 100 * g.share_ge3_hi, color=col, alpha=0.18,
                                lw=0)
            ax.plot(g.fa_per_hour, 100 * g.share_ge3, color=c, ls=ls, marker=mk, ms=3.2, lw=1.1, label=lab)
        ax.set_title(APP[app][3], pad=2)
        ax.set_xlabel("false alarms per hour (test)")
        ax.set_xlim(0, 17)
        ax.set_ylim(0, 37)
    axes[0].set_ylabel(r"onsets warned $\geq$3 s (%)")
    axes[0].legend(loc="upper left", handlelength=2.2, borderaxespad=0.1)
    fig.subplots_adjust(left=0.13, right=0.99, bottom=0.2, top=0.9, wspace=0.12)
    save(fig, "fig2_operating_curve")


# ------------------------------------------------------------------------------------------------ Fig. 3
def fig_event_study():
    E = pd.read_csv(FN / "event_study_b2000" / "event_study.csv")
    panels = [("fps_ratio", "received frame rate / baseline"), ("bytes", "bytes per second (z-score)"),
              ("iat_std", "inter-arrival std (z-score)")]
    fig, axes = plt.subplots(1, 3, figsize=(TWO, 1.95), sharex=True)
    for ax, (f, t) in zip(axes, panels):
        for app in ("meet", "teams"):
            c, mk, ls, lab = APP[app]
            g = E[(E.app == app) & (E.feature == f)].sort_values("tau")
            ax.fill_between(g.tau, g.lo, g.hi, color=c, alpha=0.18, lw=0)
            ax.plot(g.tau, g["mean"], color=c, ls=ls, marker=mk, ms=2.6, lw=1.1,
                    label=f"{lab} ({int(g.calls.max())} calls)")
        ax.axhline(1.0 if f == "fps_ratio" else 0.0, color=GREY, lw=0.6)
        ax.axvline(0, color=GREY, lw=0.6, ls="--")
        ax.set_title(t, pad=2)
        ax.set_xlabel("seconds relative to onset")
        ax.set_xticks(range(-10, 6, 5))
    axes[0].legend(loc="lower left", borderaxespad=0.1)
    fig.subplots_adjust(left=0.05, right=0.995, bottom=0.22, top=0.89, wspace=0.22)
    save(fig, "fig3_event_study")


# ------------------------------------------------------------------------------------------------ Fig. 4
def fig_capacity_drop():
    D = pd.read_csv(FN / "r2_mmsys" / "r2_mmsys_drops.csv")
    D = D[D.kind == "drop"]
    sig = [("delay_rise", "queuing delay +50 ms", INK, "-", "o"), ("rate_fall", "receive rate < 70%", MEET, "--", "s"),
           ("quality_drop", "predicted quality $-$0.5", TEAMS, "-.", "^")]
    fig, ax = plt.subplots(figsize=(ONE, 1.85))
    for col, lab, c, ls, mk in sig:
        cens = D[f"{col}_censored"].astype(str) == "True"
        v = np.sort(np.where(cens | D[col].isna(), np.inf, D[col].to_numpy(float)))
        n = len(v)
        x = np.concatenate([[0], np.repeat(v[np.isfinite(v)], 2)])
        y = np.concatenate([[0], np.repeat(np.arange(1, np.isfinite(v).sum() + 1) / n, 2)])
        x, y = np.append(x[1:], 10), np.append(y[:-1], y[-1])
        x = np.insert(x, 0, 0)
        y = np.insert(y, 0, 0)
        ax.plot(x, 100 * y, color=c, ls=ls, lw=1.2, label=lab)
        med = np.median(v)
        ax.plot([med], [50], marker=mk, color=c, ms=4, ls="none")
    ax.axhline(50, color=GREY, lw=0.5, ls=":")
    ax.set_xscale("symlog", linthresh=1, linscale=0.8)
    ax.set_xlim(0, 10)
    ax.set_xticks([0, 0.5, 1, 2, 5, 10])
    ax.set_xticklabels(["0", "0.5", "1", "2", "5", "10"])
    ax.set_ylim(0, 100)
    ax.set_xlabel("seconds after the capacity drop")
    ax.set_ylabel("drops reached (%)")
    ax.legend(loc="lower right", borderaxespad=0.1)
    fig.subplots_adjust(left=0.14, right=0.98, bottom=0.22, top=0.97)
    save(fig, "fig4_capacity_drop")


# ------------------------------------------------------------------------------------------------ Fig. 5
def fig_transfer():
    R3 = pd.read_csv(FN / "r3_labelfree.csv")
    W1 = pd.read_csv(FN / "w1_guaranteed.csv")
    rows = [("in-app", "in-application, labelled"), ("transfer (source threshold)", "transfer, source threshold"),
            ("label-free (matched rate), all unlabelled", "label-free, matched rate"),
            ("label-free (10/h), all unlabelled", "label-free, 10 alarms/h"),
            ("crc", "label-free, guaranteed (CRC)")]
    fig, ax = plt.subplots(figsize=(ONE, 2.25))
    yb = np.arange(len(rows))[::-1]
    for j, app in enumerate(("meet", "teams")):
        c = APP[app][0]
        vals, lo, hi, fa = [], [], [], []
        for key, _ in rows:
            if key == "crc":
                r = W1[(W1.setting == "transfer") & (W1.app == app) & (W1.budget == 10) &
                       (W1.version == "guaranteed, label-free")].iloc[0]
            else:
                r = R3[(R3.target == app) & (R3.condition == key)].iloc[0]
            vals.append(100 * r.share_ge3)
            lo.append(100 * r.share_ge3_lo)
            hi.append(100 * r.share_ge3_hi)
            fa.append(r.fa_per_hour)
        y = yb + (0.19 if j == 0 else -0.19)
        ax.barh(y, vals, height=0.36, color=c, alpha=0.85 if j == 0 else 0.55, hatch=None if j == 0 else "////",
                edgecolor=c, lw=0.5, label=APP[app][3])
        ax.errorbar(vals, y, xerr=[np.subtract(vals, lo), np.subtract(hi, vals)], fmt="none", ecolor=INK, lw=0.6,
                    capsize=1.5)
        for v, h_, yy, f in zip(vals, hi, y, fa):
            ax.text(h_ + 0.6, yy, f"{f:.1f}/h", va="center", ha="left")
    ax.set_yticks(yb)
    ax.set_yticklabels([lab for _, lab in rows])
    ax.set_xlim(0, 40)
    ax.set_xlabel(r"onsets warned $\geq$3 s (%)")
    ax.legend(loc="lower center", bbox_to_anchor=(0.45, 1.0), ncol=2, borderaxespad=0.1)
    fig.subplots_adjust(left=0.42, right=0.99, bottom=0.18, top=0.9)
    save(fig, "fig5_transfer")


def main():
    fig_observer()
    fig_operating_curve()
    fig_event_study()
    fig_capacity_drop()
    fig_transfer()
    print("written:", sorted(p.name for p in OUT.glob("*.pdf")))


if __name__ == "__main__":
    main()
