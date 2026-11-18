"""S4 of docs/FINAL_EXPERIMENTS_PROTOCOL.md (Round 3): the main results table in LaTeX, written from the result CSVs.

Primary endpoint (share of onsets warned >= 3 s ahead, random forest unless stated, h = 1, fa10 validation threshold)
with 95% profile-level CIs (B = 2000) and the false-alarm rate reached on the test calls, Meet and Teams.
Sources: t1_cluster_bootstrap.csv (network observer, profile-level CIs), results/main/settings_summary.csv (FA/h),
s1_receiver_stats.csv (privileged receiver). Needs booktabs.

Usage (from v2/): python 63_paper_table.py   -> results/final/paper/table_main.tex
"""
import pandas as pd

import final_common as F

OUT = F.OUT / "paper"
APPS = ("meet", "teams")


def cell(p, lo, hi):
    return f"{100 * p:.1f} [{100 * lo:.1f}, {100 * hi:.1f}]"


def main():
    T1 = pd.read_csv(F.OUT / "t1_cluster_bootstrap.csv")
    SS = pd.read_csv("results/main/settings_summary.csv")
    S1 = pd.read_csv(F.OUT / "s1_receiver_stats.csv")
    SS = SS[(SS.rule == "fa10") & (SS.h == 1) & (~SS.descriptive.astype(bool))]
    net = [("Random forest, IP/UDP (32 features)", "network model, IP/UDP", "ipudp", "random_forest"),
           ("Random forest, IP/UDP + RTP (98)", "network model, RTP", "rtp", "random_forest"),
           ("Traffic-change rule", "traffic-change rule", "ipudp", "traffic_change"),
           ("Random alarms", "random alarms", "ipudp", "random")]
    priv = [("Frame-rate history (12)", "telemetry baseline (frame-rate history)"),
            ("Receiver statistics (42)", "A: receiver statistics"),
            ("Receiver statistics + IP/UDP (74)", "B: statistics + IP/UDP")]
    lines = [r"\begin{table}[t]", r"\centering", r"\small",
             r"\caption{Onsets warned at least 3\,s ahead (\%, 95\% profile-level CI) and false alarms per hour on "
             r"held-out calls; random forest, 1\,s horizon, threshold set on validation calls for 10 false alarms per "
             r"hour. Privileged observers see receiver statistics with a 1\,s reporting delay.}",
             r"\label{tab:main}", r"\begin{tabular}{lrrrr}", r"\toprule",
             r" & \multicolumn{2}{c}{Meet} & \multicolumn{2}{c}{Teams} \\",
             r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}",
             r"Observer and method & Warned $\geq$3\,s & FA/h & Warned $\geq$3\,s & FA/h \\", r"\midrule",
             r"\multicolumn{5}{l}{\emph{Passive network observer}} \\"]
    for label, q, setting, meth in net:
        cells = []
        for app in APPS:
            r = T1[(T1.app == app) & (T1.block == "Table 1") & (T1.quantity == q)].iloc[0]
            fa = SS[(SS.app == app) & (SS.setting == setting) & (SS.method == meth)].fa_per_hour.iloc[0]
            cells += [cell(r.estimate, r.profile_lo, r.profile_hi), f"{fa:.1f}"]
        lines.append(f"\\quad {label} & " + " & ".join(cells) + r" \\")
    lines.append(r"\multicolumn{5}{l}{\emph{Privileged receiver (not deployable in the network)}} \\")
    for label, model in priv:
        cells = []
        for app in APPS:
            r = S1[(S1.app == app) & (S1.model == model)].iloc[0]
            cells += [cell(r.share_ge3, r.share_ge3_lo, r.share_ge3_hi), f"{r.fa_per_hour:.1f}"]
        lines.append(f"\\quad {label} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "table_main.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
