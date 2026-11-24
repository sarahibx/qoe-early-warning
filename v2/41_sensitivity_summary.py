"""Sensitivity of the headline conclusions to one protocol choice at a time (PROTOCOL_V2.md section 9, step 5).

Reads settings_summary.csv / settings_pairwise.csv of the main grid (results/main) and of each variant in
results/sensitivity/<variant> (written by run_sensitivity.sh -> 29_combine_settings.py). Headline cells only:
random forest, rule fa10, h = 1, both settings. For every app and variant it reports
  primary   share_ge3 of the model (and recall, false alarms per hour), with the controls traffic_change and random
  H2        model - traffic_change (share_ge3 and recall), per setting
  H3        RTP - IP/UDP for the model (share_ge3 and recall)
and a verdict per conclusion: "holds" (same CI decision as the main grid), "sensitive" (sign flips or the CI
decision changes). A cell with fewer than 20 calls containing an onset is descriptive (no CI, no verdict).

Note: under wmax5 (credited onsets s+h+1 <= t <= s+6) a warning delivered >= 3 s needs t in {s+5, s+6}, so
share_ge3 is structurally capped there; recall (any credited warning) is the comparable measure for that variant.

Usage (from v2/): python 41_sensitivity_summary.py
Outputs: results/sensitivity/sensitivity_summary.csv, results/sensitivity/sensitivity_verdicts.csv
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("results")
VARIANTS = {"main": ROOT / "main", "shift0": ROOT / "sensitivity/shift0", "shift2": ROOT / "sensitivity/shift2",
            "wmax5": ROOT / "sensitivity/wmax5", "decoded": ROOT / "sensitivity/decoded"}
DESCRIPTION = {"main": "label shift +1, credited window s+2..s+11, received-frame label",
               "shift0": "label shift 0", "shift2": "label shift +2", "wmax5": "credited window s+2..s+6",
               "decoded": "decoded-frame label"}
MODEL = "random_forest"


def decision(lo, hi):
    if np.isnan(lo) or np.isnan(hi):
        return "descriptive"
    return "positive" if lo > 0 else "negative" if hi < 0 else "null"


def main():
    rows, diffs = [], []
    for v, d in VARIANTS.items():
        S = pd.read_csv(d / "settings_summary.csv")
        P = pd.read_csv(d / "settings_pairwise.csv")
        S = S[(S.rule == "fa10") & (S.h == 1) & S.method.isin([MODEL, "traffic_change", "random"])]
        for _, r in S.iterrows():
            rows.append(dict(variant=v, app=r.app, setting=r.setting, method=r.method, events=r.events,
                             calls_with_onset=r.calls_with_onset, descriptive=r.descriptive,
                             **{f"{k}{s}": r[f"{k}{s}"] for k in ("share_ge3", "recall")
                                for s in ("", "_lo", "_hi")}, fa_per_hour=r.fa_per_hour))
        P = P[(P.rule == "fa10") & (P.h == 1) & (P.method_a == MODEL)
              & P.kind.isin(["H2_model_minus_traffic", "H3_rtp_minus_ipudp"])]
        for _, r in P.iterrows():
            diffs.append(dict(variant=v, app=r.app, kind=r.kind.split("_")[0],
                              setting=r.setting_a if r.kind.startswith("H2") else "rtp-ipudp",
                              **{f"{k}{s}": r[f"{k}{s}"] for k in ("share_ge3", "recall")
                                 for s in ("", "_lo", "_hi")}))
    A = pd.DataFrame(rows)
    D = pd.DataFrame(diffs)
    out = ROOT / "sensitivity"
    A.to_csv(out / "sensitivity_summary.csv", index=False)

    # verdicts: primary (model share_ge3 / recall vs random, through the CI of the model itself) and H2 / H3
    ver = []
    prim = A[A.method == MODEL]
    for (app, s), g in prim.groupby(["app", "setting"]):
        base = g[g.variant == "main"].iloc[0]
        for _, r in g[g.variant != "main"].iterrows():
            for k in ("share_ge3", "recall"):
                ver.append(dict(app=app, conclusion="primary (model level)", setting=s, metric=k, variant=r.variant,
                                main=base[k], main_lo=base[f"{k}_lo"], main_hi=base[f"{k}_hi"],
                                value=r[k], lo=r[f"{k}_lo"], hi=r[f"{k}_hi"],
                                main_decision=decision(base[f"{k}_lo"], base[f"{k}_hi"]),
                                decision=decision(r[f"{k}_lo"], r[f"{k}_hi"])))
    for (app, kind, s), g in D.groupby(["app", "kind", "setting"]):
        base = g[g.variant == "main"]
        for _, r in g[g.variant != "main"].iterrows():
            for k in ("share_ge3", "recall"):
                b = base.iloc[0] if len(base) else None
                ver.append(dict(app=app, conclusion=kind, setting=s, metric=k, variant=r.variant,
                                main=np.nan if b is None else b[k], main_lo=np.nan if b is None else b[f"{k}_lo"],
                                main_hi=np.nan if b is None else b[f"{k}_hi"], value=r[k], lo=r[f"{k}_lo"],
                                hi=r[f"{k}_hi"],
                                main_decision="descriptive" if b is None else decision(b[f"{k}_lo"], b[f"{k}_hi"]),
                                decision=decision(r[f"{k}_lo"], r[f"{k}_hi"])))
    V = pd.DataFrame(ver)
    V["verdict"] = np.where((V.main_decision == "descriptive") | (V.decision == "descriptive"), "descriptive",
                            np.where(V.main_decision == V.decision, "holds", "sensitive"))
    V["note"] = np.where((V.variant == "wmax5") & (V.metric == "share_ge3"),
                         "share_ge3 structurally capped under wmax5; read recall", "")
    V.to_csv(out / "sensitivity_verdicts.csv", index=False)

    pd.set_option("display.width", 250)
    pct = V.copy()
    for c in ("main", "main_lo", "main_hi", "value", "lo", "hi"):
        pct[c] = (100 * pct[c]).round(1)
    print(pct[["app", "conclusion", "setting", "metric", "variant", "main", "main_lo", "main_hi", "value", "lo", "hi",
               "main_decision", "decision", "verdict"]].to_string(index=False))


if __name__ == "__main__":
    main()
