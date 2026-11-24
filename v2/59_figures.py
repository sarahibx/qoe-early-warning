"""R5 of the final-report task list: publication figures (vector PDF + PNG preview) from the final result tables.

One style for every figure: categorical slots of the validated default palette in fixed order (blue, orange, aqua,
yellow), a neutral gray for chance / reference, marker and line style as secondary encoding, recessive grid, embedded
TrueType fonts. Output: results/final/figures/fig<N>_<name>.pdf/.png and FIGURES.md (figure -> claim -> source table).

Usage (from v2/): python 59_figures.py
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q

R = F.OUT
OUT = R / "figures"
BLUE, ORANGE, AQUA, YELLOW, GRAY = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#8a8984"
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#ffffff"
APPC = {"meet": BLUE, "teams": ORANGE}
plt.rcParams.update({"pdf.fonttype": 42, "ps.fonttype": 42, "font.size": 8.5, "axes.titlesize": 9,
                     "axes.labelsize": 8.5, "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 7.5,
                     "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.titlecolor": INK, "axes.titlelocation": "left", "figure.facecolor": SURF,
                     "axes.facecolor": SURF, "savefig.facecolor": SURF})
CLAIMS = []


def note(fig, text, width=150, **_):
    import textwrap
    fig.tight_layout()
    fig.text(0.01, 0.0, chr(10).join(textwrap.wrap(text, width)), fontsize=7, color=INK2, va="top")


def style(ax, ygrid=True):
    ax.grid(axis="y" if ygrid else "both", color=GRID, lw=0.6)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)


def save(fig, name, claim, source):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight", metadata={"CreationDate": None})   # byte-reproducible
    fig.savefig(OUT / f"{name}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    CLAIMS.append((name, claim, source))


def fig_operating_curve():
    T = pd.read_csv(R / "r1_operating_curve.csv")
    meth = [(("ipudp", "random_forest"), "Network model, IP/UDP", BLUE, "o", "-"),
            (("rtp", "random_forest"), "Network model, IP/UDP + RTP", ORANGE, "s", "-"),
            (("ipudp", "traffic_change"), "Traffic-change rule", AQUA, "^", "--"),
            (("ipudp", "random"), "Random alarms", GRAY, "v", ":")]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.9), sharey=True)
    for ax, app in zip(axes, ("meet", "teams")):
        for (s, m), lab, c, mk, ls in meth:
            g = T[(T.app == app) & (T.h == 1) & (T.setting == s) & (T.method == m)].sort_values("budget")
            g = g.drop_duplicates(["share_ge3", "fa_per_hour"])
            ax.plot(g.fa_per_hour, 100 * g.share_ge3, color=c, marker=mk, ls=ls, lw=1.8, ms=5, label=lab, zorder=3)
            ax.errorbar(g.fa_per_hour, 100 * g.share_ge3,
                        yerr=[100 * (g.share_ge3 - g.share_ge3_lo), 100 * (g.share_ge3_hi - g.share_ge3)],
                        fmt="none", ecolor=c, elinewidth=0.9, alpha=0.8, zorder=2)
            part = g[g.folds_not_reachable > 0]
            ax.scatter(part.fa_per_hour, 100 * part.share_ge3, s=46, facecolors=SURF, edgecolors=c, lw=1.3,
                       marker=mk, zorder=4)
        ax.set_xscale("symlog", linthresh=1)
        ax.set_xlim(-0.05, 25)
        ax.set_xticks([0, 1, 2, 5, 10, 20])
        ax.set_xticklabels(["0", "1", "2", "5", "10", "20"])
        ax.set_title(app.capitalize())
        ax.set_xlabel("false alarms per hour on test calls")
        style(ax, ygrid=False)
    axes[0].set_ylabel("onsets warned ≥ 3 s ahead (%)")
    axes[0].legend(frameon=False, loc="upper left")
    note(fig, "h = 1 s; validation budgets 1, 2, 5, 10, 20 FA/h; mean of five partitions, 95% CI. Open "
             "markers: in some folds the budget could not be reached on the validation calls (no alarms there).",
             fontsize=7, color=INK2)
    save(fig, "fig1_operating_curve", "Warned share across false-alarm budgets; the model exceeds chance at every "
         "budget, and 1 FA/h cannot be resolved with the available validation time (R1, T2).",
         "r1_operating_curve.csv")


def fig_event_study():
    E = pd.read_csv(R / "event_study_b2000" / "event_study.csv")
    panels = [("fps_ratio", "received fps / baseline"), ("bytes", "bytes / s (z vs normal)"),
              ("iat_std", "inter-arrival std (z vs normal)")]
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.4), sharex=True)
    for ax, (f, t) in zip(axes, panels):
        for app in ("meet", "teams"):
            g = E[(E.app == app) & (E.feature == f)].sort_values("tau")
            ax.fill_between(g.tau, g.lo, g.hi, color=APPC[app], alpha=0.16, lw=0)
            ax.plot(g.tau, g["mean"], color=APPC[app], lw=1.8, marker="o" if app == "meet" else "s", ms=2.8,
                    label=app.capitalize())
        ax.axhline(1.0 if f == "fps_ratio" else 0.0, color=INK2, lw=0.7)
        ax.axvline(0, color=INK2, lw=0.7, ls="--")
        if f == "fps_ratio":
            ax.axhline(0.6, color=INK2, lw=0.7, ls=":")
        ax.set_title(t)
        ax.set_xlabel("seconds relative to onset")
        style(ax)
    axes[0].legend(frameon=False, loc="lower left")
    note(fig, "Mean over calls with an onset and a usable control period (Meet 23, Teams 85), 95% "
         "profile-level CI (B = 2000).")
    save(fig, "fig2_event_study", "On average, Teams byte rate departs from normal ~6 s and inter-arrival variability "
         "~3 s before the onset; Meet features move with the frame rate 2-4 s before (T5; averages only, not a "
         "per-onset ordering).", "event_study_b2000/event_study.csv, t5_precedence.csv")


def fig_decline():
    O = pd.read_csv(R / "t4_decline_onsets.csv")
    S = pd.read_csv(R / "t4_decline_start.csv")
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.5), gridspec_kw=dict(width_ratios=[1, 1.25]))
    ax = axes[0]
    xs = np.arange(0, 7)
    for i, app in enumerate(("meet", "teams")):
        g = O[O.app == app]
        share = np.array([(g.D == x).mean() for x in xs]) * 100
        ax.bar(xs + (i - 0.5) * 0.38, share, width=0.36, color=APPC[app], label=f"{app.capitalize()} ({len(g)})")
    ax.set_xticks(xs)
    ax.set_xlabel("visible decline before onset, D (s)")
    ax.set_ylabel("onsets (%)")
    ax.set_title("a  Visible decline before the onset")
    ax.legend(frameon=False)
    style(ax)
    ax = axes[1]
    cols = [("onset_ge3", "≥ 3 s before onset"), ("decline_ge0", "≥ 0 s before decline"),
            ("decline_ge3", "≥ 3 s before decline")]
    for i, app in enumerate(("meet", "teams")):
        r = S[(S.app == app) & (S.setting == "ipudp") & (S.method == "random_forest")].iloc[0]
        for j, (c, lab) in enumerate(cols):
            x = i * 4 + j
            ax.bar(x, 100 * r[c], color=APPC[app], alpha=[1.0, 0.65, 0.4][j], width=0.8)
            ax.errorbar(x, 100 * r[c], yerr=[[100 * (r[c] - r[f"{c}_lo"])], [100 * (r[f"{c}_hi"] - r[c])]],
                        ecolor=INK2, elinewidth=0.9)
    ax.set_xticks([0, 1, 2, 4, 5, 6])
    ax.set_xticklabels([l for _, l in cols] * 2, rotation=30, ha="right", fontsize=7)
    ax.text(1, 1.0, "Meet", transform=ax.get_xaxis_transform(), ha="center", va="top", color=INK)
    ax.text(5, 1.0, "Teams", transform=ax.get_xaxis_transform(), ha="center", va="top", color=INK)
    ax.set_ylabel("onsets warned (%)")
    ax.set_ylim(0, 34)
    ax.set_title("b  Onsets warned, IP/UDP model, 10 FA/h")
    style(ax)
    fig.tight_layout(w_pad=2.5)
    save(fig, "fig3_decline_start", "Most warnings precede any visible frame-rate decline: 11.1% (Meet) and 11.5% "
         "(Teams) of onsets are warned >= 3 s before the decline starts (T4).",
         "t4_decline_onsets.csv, t4_decline_start.csv")


def fig_timelines():
    meta = json.loads((R / "t8_error_analysis_meta.json").read_text())["examples"]
    base, _, cids, cols = F.s42.load_app("teams", "ipudp", F.CACHE)
    st = F.load_store("teams", "ipudp", 0)
    ib, ii = cols.index("bytes"), cols.index("iat_std")
    rs = R / "w5_alarm_reasons.csv"                 # W5: a reason per alarm (Teams, draw 0 = partition 0)
    why = {}
    if rs.exists():
        A = pd.read_csv(rs)
        A = A[(A.app == "teams") & (A.draw == 0)]
        short = {1: "bytes fell", 2: "bytes rose", 3: "packets fell", 4: "packets rose", 5: "timing", 6: "bursts",
                 7: "sizes", 8: "silent second"}
        why = {(r.call_id, int(r.second)): short[int(r.reason_id)] for r in A.itertuples()}
    fig, axes = plt.subplots(4, 3, figsize=(7.2, 6.0), sharex="col")
    titles = {"warned": "Warned onset", "missed": "Missed onset", "false_alarm": "False alarm"}
    for j, kind in enumerate(("warned", "missed", "false_alarm")):
        c, x = meta[kind]["call_id"], meta[kind]["second"]
        d = base[c]
        fk = st["folds"][st["fold_of"][c]]
        sc = fk["scores"][("random_forest", 1)][c]
        thr = fk["thr"][("random_forest", 1)]["fa10"]
        al = Q.alarm_list(sc, thr)
        tt = np.arange(d["n"])
        series = [(d["fps"], "fps"), (d["X"][:, ib] / 1e3, "kB / s"), (d["X"][:, ii] * 1e3, "inter-arrival std (ms)"),
                  (sc, "model score")]
        for i, (y, lab) in enumerate(series):
            ax = axes[i, j]
            ax.plot(tt, y, color=BLUE, lw=1.4)
            if i == 0:
                ax.plot(tt, d["bases"], color=INK2, lw=0.8, ls="--")
                ax.plot(tt, 0.6 * d["bases"], color=INK2, lw=0.7, ls=":")
                ax.set_title(f"{titles[kind]} ({x} s)")
            if i == 3:
                ax.axhline(thr, color=INK2, lw=0.8, ls="--")
                ax.set_xlabel("seconds since call start")
            for t in d["on"]:
                ax.axvline(t, color=INK, lw=1.0, ls="-.")
            for s in al:
                ax.axvline(s, color=ORANGE, lw=1.3)
                if i == 3 and (c, int(s)) in why:
                    ax.text(s + 0.6, 0.98, why[(c, int(s))], transform=ax.get_xaxis_transform(), rotation=90,
                            fontsize=6, color=INK, va="top", ha="left")
            ax.axvspan(0, 10, color=GRID, alpha=0.5, lw=0)
            if j == 0:
                ax.set_ylabel(lab)
            style(ax)
    note(fig, "Teams, partition 0, examples drawn at random (seed 7). Dash-dot: onsets; orange: alarms; "
             "dashed / dotted: baseline and 0.6 x baseline (top) or the 10 FA/h threshold (bottom); shaded: first 10 s, "
             "not monitored. Text at an alarm (bottom): its reason, from the feature family with the largest TreeSHAP "
             "contribution (W5).")
    save(fig, "fig4_timelines", "What hits, misses and false alarms look like: a warned collapse, a short dip with no "
         "traffic signature, and a 'false' alarm before a freeze the onset rule ignores (T8).",
         "t8_error_analysis_meta.json (examples), score store")


def fig_baselines():
    T = pd.read_csv(R / "t6_temporal_baselines.csv")
    T = T[T.rule == "fa10"]
    order = [("random_forest", "Random forest (per-second features)", BLUE, "o"),
             ("gru", "GRU over the last 11 s", ORANGE, "s"), ("cusum", "CUSUM change-point", AQUA, "^"),
             ("random", "Random alarms", GRAY, "v")]
    fig, ax = plt.subplots(figsize=(4.6, 2.4))
    for i, app in enumerate(("meet", "teams")):
        for j, (m, lab, c, mk) in enumerate(order):
            r = T[(T.app == app) & (T.method == m)].iloc[0]
            y = i * 5 + j
            ax.errorbar(100 * r.share_ge3, y, xerr=[[100 * (r.share_ge3 - r.share_ge3_lo)],
                                                     [100 * (r.share_ge3_hi - r.share_ge3)]],
                        fmt=mk, color=c, ms=5, elinewidth=1.2, label=lab if i == 0 else None)
    ax.set_yticks([1.5, 6.5])
    ax.set_yticklabels(["Meet", "Teams"])
    ax.invert_yaxis()
    ax.set_xlabel("onsets warned ≥ 3 s ahead (%), 10 FA/h, h = 1 s")
    ax.legend(frameon=False, loc="center left", bbox_to_anchor=(1.01, 0.5))
    style(ax, ygrid=False)
    ax.grid(axis="x", color=GRID, lw=0.6)
    save(fig, "fig5_temporal_baselines", "Neither a change-point detector nor a sequence model beats the random "
         "forest (T6).", "t6_temporal_baselines.csv")


def fig_transfer():
    L = pd.read_csv(R / "t10_transfer_labels.csv")
    U = pd.read_csv(R / "r3_labelfree_subsets.csv")
    A = pd.read_csv(R / "r3_labelfree.csv")
    fig, axes = plt.subplots(2, 2, figsize=(7.2, 4.6), sharex=True, sharey="row")
    for j, app in enumerate(("meet", "teams")):
        lab = L[(L.target == app) & (L["mode"] == "recalibrate")].sort_values("k_lab")
        unl = U[(U.target == app) & (U.rate == "matched")].sort_values("n_unlabelled")
        allu = A[(A.target == app) & (A.condition.str.startswith("label-free (matched"))].iloc[0]
        ina = A[(A.target == app) & (A.condition == "in-app")].iloc[0]
        trs = A[(A.target == app) & (A.condition.str.startswith("transfer"))].iloc[0]
        for i, (y, lo, hi, sc) in enumerate((("share_ge3", "share_p10", "share_p90", 100),
                                             ("fa_per_hour", "fa_p10", "fa_p90", 1))):
            ax = axes[i, j]
            ax.plot(lab.k_lab, sc * lab[y], color=ORANGE, marker="s", lw=1.8, label="labelled calls: threshold reset")
            ax.fill_between(lab.k_lab, sc * lab[lo], sc * lab[hi], color=ORANGE, alpha=0.14, lw=0)
            ax.plot(unl.n_unlabelled, sc * unl[y], color=BLUE, marker="o", lw=1.8,
                    label="unlabelled calls: alarm-rate matching")
            ax.fill_between(unl.n_unlabelled, sc * unl[lo], sc * unl[hi], color=BLUE, alpha=0.14, lw=0)
            ax.errorbar([120], [sc * allu[y]], yerr=[[sc * (allu[y] - allu[f"{y}_lo"])], [sc * (allu[f"{y}_hi"] - allu[y])]],
                        fmt="o", color=BLUE, mfc=SURF, ms=6, elinewidth=1.1)
            for r, ls, nm in ((ina, "--", "in-app"), (trs, ":", "transfer")):
                ax.axhline(sc * r[y], color=INK2, lw=0.9, ls=ls)
                ax.text(75, sc * r[y], nm, fontsize=7, color=INK2, va="bottom", ha="center")
            if i == 1:
                ax.axhline(10, color=INK, lw=0.6, alpha=0.4)
                ax.set_xlabel("target calls used")
            ax.set_xscale("log")
            ax.set_xticks([5, 10, 20, 40, 120])
            ax.set_xticklabels(["5", "10", "20", "40", "all"])
            ax.minorticks_off()
            if i == 0:
                ax.set_title(f"Target {app.capitalize()}")
            style(ax)
    axes[0, 0].set_ylabel("target onsets warned ≥ 3 s (%)")
    axes[1, 0].set_ylabel("false alarms per hour")
    axes[0, 0].legend(frameon=False, loc="upper right")
    note(fig, "Meet <-> Teams transfer, IP/UDP, 10 FA/h. Lines: mean of 20 draws, band 10th-90th "
             "percentile; open marker: all unlabelled target calls, five-partition mean with 95% CI.")
    save(fig, "fig6_transfer_calibration", "Setting the threshold from unlabelled target traffic recovers half of the "
         "transfer loss without labels; a few labelled calls overshoot the false-alarm budget (R3, T10).",
         "t10_transfer_labels.csv, r3_labelfree_subsets.csv, r3_labelfree.csv")


def fig_adaptation():
    C = pd.read_csv(R / "s2_adaptation_curves.csv")
    O = pd.read_csv(R / "s2_adaptation_onsets.csv")
    sig = [("fps", "received frame rate", BLUE, "o", "-"), ("rx_bitrate", "received bit rate", ORANGE, "s", "-"),
           ("rx_frame_bytes", "bytes per frame", AQUA, "^", "--")]
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.5), gridspec_kw=dict(width_ratios=[1, 1, 0.9]))
    for ax, app in zip(axes[:2], ("meet", "teams")):
        for k, lab, c, mk, ls in sig:
            g = C[(C.app == app) & (C.signal == k)].sort_values("rel_s")
            ax.fill_between(g.rel_s, g.lo, g.hi, color=c, alpha=0.15, lw=0)
            ax.plot(g.rel_s, g["median"], color=c, lw=1.8, marker=mk, ms=2.6, ls=ls, label=lab)
        ax.axhline(1.0, color=INK2, lw=0.7)
        ax.axvline(0, color=INK2, lw=0.7, ls="--")
        ax.set_ylim(0, 1.45)
        ax.set_title(f"{app.capitalize()}: median / pre-onset level")
        ax.set_xlabel("seconds relative to onset")
        style(ax)
    axes[0].legend(frameon=False, loc="lower left")
    ax = axes[2]
    for app, mk in (("meet", "o"), ("teams", "s")):
        g = C[(C.app == app) & (C.signal == "share_height_below_ref")].sort_values("rel_s")
        ax.fill_between(g.rel_s, 100 * g.lo, 100 * g.hi, color=APPC[app], alpha=0.15, lw=0)
        ax.plot(g.rel_s, 100 * g["median"], color=APPC[app], lw=1.8, marker=mk, ms=2.6, label=app.capitalize())
    ax.axvline(0, color=INK2, lw=0.7, ls="--")
    ax.set_title("frame height below pre-onset (%)")
    ax.set_xlabel("seconds relative to onset")
    ax.legend(frameon=False, loc="upper left")
    style(ax)
    n = O.groupby("app").size()
    note(fig, f"Receiver view of the remote sender around every onset (Meet {n.get('meet', 0)}, Teams "
         f"{n.get('teams', 0)}); pre-onset level = median of seconds -15 to -6; bands 95% profile-level CI.")
    save(fig, "fig7_adaptation", "Meet lowers frame rate and bit rate together with frame size and resolution "
         "unchanged (gradual onsets); Teams holds the frame rate, cuts bytes per frame and, in a third of onsets, "
         "resolution, until the frame rate collapses (S2).", "s2_adaptation_curves.csv, s2_adaptation_tests.csv")


def fig_lead_cdf():
    C = pd.read_csv(R / "u3_lead_cdf.csv")
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.5), sharey=True)
    for ax, app in zip(axes, ("meet", "teams")):
        for m, lab, c, mk, ls in (("random_forest", "Network model, IP/UDP", BLUE, "o", "-"),
                                  ("random", "Random alarms", GRAY, "v", ":")):
            g = C[(C.app == app) & (C.method == m)].sort_values("warning_s")
            ax.fill_between(g.warning_s, 100 * g.lo, 100 * g.hi, color=c, alpha=0.15, lw=0, step="post")
            ax.step(g.warning_s, 100 * g.share, where="post", color=c, lw=1.8, ls=ls, label=lab)
            ax.plot(g.warning_s, 100 * g.share, color=c, lw=0, marker=mk, ms=3.5)
        ax.axvline(3, color=INK2, lw=0.7, ls="--")
        ax.set_xlim(0, 10)
        ax.set_xticks(range(0, 11, 2))
        ax.set_title(app.capitalize())
        ax.set_xlabel("delivered warning at least x seconds")
        style(ax)
    axes[0].set_ylabel("onsets warned (%)")
    axes[0].legend(frameon=False, loc="upper right")
    note(fig, "Primary operating point (random forest, IP/UDP, 1 s horizon, threshold for 10 false alarms per hour on "
         "validation calls); five-draw mean, 95% profile-level CI. The dashed line marks the 3 s endpoint.")
    save(fig, "fig8_lead_time", "How much lead time the alarms deliver: the share of onsets warned falls steadily with "
         "the required lead; few onsets are warned more than 6 s ahead (U3).", "u3_lead_cdf.csv")


ROUND6 = [("fig9_guaranteed_threshold", "Guaranteed thresholds keep the per-call false-alarm rate within budget but "
            "allow pooled rates above it; realised against target rate (W1).", "w1_guaranteed.csv (72_guaranteed_threshold.py)"),
           ("fig10_lead_model", "Jitter-buffer delay rises before the frame rate falls; the queue model underpredicts the "
            "lead (W3).", "w3_mmsys_drops.csv, w3_event_study.csv (73_lead_model.py)"),
           ("fig11_costbenefit", "Net degraded seconds saved per hour under ASSUMED action success, savings and cost "
            "(W5).", "w5_costbenefit_grid.csv (75_operator_value.py)")]


def main():
    for f in (fig_operating_curve, fig_event_study, fig_decline, fig_timelines, fig_baselines, fig_transfer,
              fig_adaptation, fig_lead_cdf):
        f()
    lines = ["# Figures", "", "Regenerate: `python 59_figures.py` (from `v2/`; also run by `reproduce_final.sh`).", "",
             "| Figure | Claim it supports | Source table(s) |", "|---|---|---|"]
    for n, c, s in ROUND6:                                   # drawn by their own scripts (Round 6)
        if (OUT / f"{n}.pdf").exists():
            CLAIMS.append((n, c, s))
    lines += [f"| `{n}.pdf` | {c} | `{s}` |" for n, c, s in CLAIMS]
    (OUT / "FIGURES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
