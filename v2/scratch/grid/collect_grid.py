"""Collect the diagnostic grid (SCRATCH: draw 0, random forest, h = 1/3/5, valF1 threshold) from
scratch/grid/<label>_<window>/ into scratch/grid/grid_table.csv, grid_delivered.csv and grid_table.md.

Usage (from v2/): python scratch/grid/collect_grid.py
"""
import json
from pathlib import Path

import pandas as pd

import qoe_common as Q

G = Path("scratch/grid")
LABELS, WINDOWS, APPS = ("decoded", "received"), ("v1", "corrected", "exact"), ("meet", "teams", "webex")


def main():
    rows, drows = [], []
    for lab in LABELS:
        for win in WINDOWS:
            for app in APPS:
                d = G / f"{lab}_{win}"
                hd = pd.read_csv(d / f"cv_in_lab_{app}_shift1_headline.csv")
                pw = pd.read_csv(d / f"cv_in_lab_{app}_shift1_pairwise.csv")
                meta = json.loads((d / f"cv_in_lab_{app}_shift1_meta.json").read_text())
                dl = pd.read_csv(d / f"cv_in_lab_{app}_shift1_delivered.csv")
                for h in (1, 3, 5):
                    r = hd[(hd.rule == "valF1") & (hd.method == "random_forest") & (hd.h == h)].iloc[0]
                    v = hd[(hd.rule == "valF1") & (hd.method == "vr_random_forest") & (hd.h == h)].iloc[0]
                    p = pw[(pw.kind == "F1_valF1") & (pw.h == h) & (pw.a == "random_forest")
                           & (pw.b == "vr_random_forest")].iloc[0]
                    rows.append(dict(label=lab, window=win, app=app, h=h, onsets=int(r.events), warned=int(r.warned),
                                     calls_with_onset=meta.get("calls_with_onset"), recall=r.recall, f1=r.f1,
                                     f1_lo=r.f1_lo, f1_hi=r.f1_hi, fa_per_hour=r.fa_per_hour,
                                     fa_per_hour_strict=r.fa_per_hour_strict, vr_f1=v.f1, vr_warned=v.warned,
                                     f1_minus_vr=p["diff"], f1_minus_vr_lo=p.lo, f1_minus_vr_hi=p.hi))
                    for m in ("random_forest", "vr_random_forest"):
                        q = dl[(dl.rule == "valF1") & (dl.method == m) & (dl.h == h)]
                        if len(q):
                            drows.append(dict(label=lab, window=win, app=app, **q.iloc[0].to_dict()))
    T, D = pd.DataFrame(rows), pd.DataFrame(drows)
    # runs started before 05 wrote calls_with_onset: fill from the label check (26_label_v2_check.py), which
    # counts the same onsets (primary event definition, shift +1) on the same calls
    ag = pd.read_csv("results/label_v2_agreement.csv").set_index("app")
    for lab in LABELS:
        m = (T.label == lab) & T.calls_with_onset.isna()
        T.loc[m, "calls_with_onset"] = T.loc[m, "app"].map(ag[f"calls_with_onset_{lab}"])
    T["descriptive"] = T.calls_with_onset.astype(int) < Q.MIN_CALLS_WITH_ONSET
    D = D.merge(T[["label", "window", "app", "h", "descriptive"]], on=["label", "window", "app", "h"])
    T.to_csv(G / "grid_table.csv", index=False)
    D.to_csv(G / "grid_delivered.csv", index=False)
    md = ["# Diagnostic grid -- SCRATCH (draw 0, random forest, valF1 threshold; not results)", "",
          "Six combinations of label (decoded, received) and window (v1: s + h <= t <= s + 10; corrected: "
          "s + h + 1 <= t <= s + 11; exact: t = s + h + 1). FA/h: masked hours excluded / strict (every unmatched "
          "alarm over every monitored hour). RF - vr_: F1 difference to the validation-calibrated random control, "
          f"paired group-bootstrap 95% CI. *Descriptive* (fewer than {Q.MIN_CALLS_WITH_ONSET} calls with an onset: "
          "received-label Webex, 14 calls): point estimates only, no CI.", "",
          "| label | window | app | h | recall n/N | F1 | FA/h | FA/h strict | RF - vr_ F1 [CI] |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in T.itertuples():
        app = f"{r.app} *(descriptive)*" if r.descriptive else r.app
        d = f"{r.f1_minus_vr:+.3f}" if r.descriptive else \
            f"{r.f1_minus_vr:+.3f} [{r.f1_minus_vr_lo:+.3f}, {r.f1_minus_vr_hi:+.3f}]"
        md.append(f"| {r.label} | {r.window} | {app} | {r.h} | {r.warned}/{r.onsets} | {r.f1:.3f} | "
                  f"{r.fa_per_hour:.1f} | {r.fa_per_hour_strict:.1f} | {d} |")
    md += ["", "## Delivered warning (t - s - 1 - 0.083 s) of the credited onsets, random forest vs vr_", "",
           "n/N = onsets warned with delivered warning >= x s / all onsets; vr_ = mean count over 100 seeds. "
           "Zero-warning = credited onsets with t - s - 1 = 0 (possible only under the v1 window at h = 1).", "",
           "| label | window | app | h | warned | zero-warning | >= 3 s n/N (vr_) | >= 3 s RF - vr_ [CI] | "
           ">= 5 s n/N (vr_) | >= 5 s RF - vr_ [CI] | median delivered (s) |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    R_ = D[D.method == "random_forest"].set_index(["label", "window", "app", "h"])
    V_ = D[D.method == "vr_random_forest"].set_index(["label", "window", "app", "h"])
    for k, r in R_.iterrows():
        v = V_.loc[k]
        cells = []
        for x in (3, 5):
            cells.append(f"{r[f'n_ge{x}']:.0f}/{r.onsets} ({v[f'n_ge{x}']:.1f})")
            dd = r[f"share_ge{x}_minus_vr"]
            cells.append(f"{dd:+.2f}" if r.descriptive else
                         f"{dd:+.2f} [{r[f'share_ge{x}_minus_vr_lo']:+.2f}, {r[f'share_ge{x}_minus_vr_hi']:+.2f}]")
        app = f"{k[2]} *(descriptive)*" if r.descriptive else k[2]
        md.append(f"| {k[0]} | {k[1]} | {app} | {k[3]} | {r.warned:.0f}/{r.onsets} | {r.n_zero_warning:.0f} | "
                  + " | ".join(cells) + f" | {r.median_delivered_s:.2f} |")
    (G / "grid_table.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    pd.set_option("display.width", 250)
    print(T.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
