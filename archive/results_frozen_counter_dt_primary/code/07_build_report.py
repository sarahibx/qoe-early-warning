"""Build FINAL_REPORT.md from report_src/FINAL_REPORT.template.md.

Placeholders {{name}} are replaced by tables generated from the saved result files, so no table in the
report is typed by hand (ground rule 5). Prose numbers in the template are written by hand and must be
checked against the tables after every rerun.

  {{audit}} {{duration}} {{sweep}} {{lag}} {{lag10}} {{shiftsens}} {{tcdiag}} {{droptail}} {{estimator}}
  {{featimp}} {{transfer}} {{altlabels}} {{profiles}} {{impsplit}}
  {{leadcdf:<app>}}          lead-time table for in_lab <app> (shift 0)
  {{section:<header text>}}  a section of results/tables_cv.md (header line removed)

Usage: python 07_build_report.py
"""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

R = Path("results")
FROZEN = Path("results_frozen_combined")      # original-pipeline results (both directions mixed, original labels)
CAL = json.loads((R / "calibration.json").read_text())["label_shift_s"] if (R / "calibration.json").exists() else {}


def rpath(name):
    """Prefer the corrected-pipeline file in results/, fall back to the frozen original-pipeline one."""
    return R / name if (R / name).exists() else FROZEN / name
TEMPLATE = Path("report_src/FINAL_REPORT.template.md")
OUT = Path("FINAL_REPORT.md")


def md(rows, header):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    return "\n".join(out + ["| " + " | ".join(map(str, r)) + " |" for r in rows])


def audit():
    a = pd.read_csv(rpath("audit_table.csv"))
    rows = [[r.dataset, r.app, int(r.calls_listed), int(r.calls_loaded), f"{r.hours:.2f}", f"{r.rtp_ok_pct:.0f}%",
             int(r.events), int(r.calls_with_event)] for r in a.itertuples()]
    return md(rows, ["dataset", "app", "calls listed", "calls loaded", "hours", "RTP ok (>=90% of packets)",
                     "events", "calls with event"])


def duration():
    p = pd.read_csv(rpath("audit_per_call.csv"))
    rows = []
    for (ds, app), g in p.groupby(["dataset", "app"]):
        s = g["seconds"]
        rows.append([ds, app, len(g), f"{s.median():.0f}", f"{100 * (s >= 20).mean():.1f}%", f"{100 * (s >= 30).mean():.1f}%",
                     f"{s.max():.0f}"])
    return md(rows, ["dataset", "app", "calls", "median s", "% calls >= 20 s", "% calls >= 30 s", "max s"])


def sweep():
    s = pd.read_csv(rpath("threshold_sweep.csv"))
    wide = s.pivot(index="variant", columns="app", values="events_per_hour")
    order = list(dict.fromkeys(s.variant))
    rows = [[v] + [f"{wide.loc[v, a]:.2f}" for a in ("meet", "teams", "webex")] for v in order]
    return md(rows, ["variant", "meet events/h", "teams events/h", "webex events/h"])


def lag():
    p = R / "lag_table.csv"
    if not p.exists():
        return "_(lag table not generated yet)_"
    d = pd.read_csv(p)
    lags = sorted(d.best_lag.dropna().unique())
    rows = []
    for (ds, app), g in d.groupby(["dataset", "app"]):
        c = g.best_lag.value_counts()
        rows.append([ds, app, len(g), int(g.best_lag.notna().sum())] + [int(c.get(l, 0)) for l in lags])
    return md(rows, ["dataset", "app", "calls", "calls with a lag"] + [f"{int(l):+d}" for l in lags])


def leadcdf(app):
    s = CAL.get(app, 0)
    d = pd.read_csv(R / (f"cv_in_lab_{app}_shift{s}_leadcdf.csv" if s else f"cv_in_lab_{app}_leadcdf.csv"))
    rows = []
    for m in ("traffic_change", "logreg", "random_forest", "hgb", "random"):
        g = d[d.method == m]
        cells = []
        for x in (1, 3, 5, 7):
            r = g[g.lead_at_least_s == x].iloc[0]
            cells.append(f"{r.recall:.2f} [{r.lo:.2f}, {r.hi:.2f}]")
        rows.append([m, f"{g.fa_per_hour.iloc[0]:.1f}"] + cells)
    return md(rows, ["method", "realised FA/h", "warned >= 1 s ahead", ">= 3 s", ">= 5 s", ">= 7 s"])


def dircheck():
    p = R / "direction_check_summary.csv"
    if not p.exists():
        return _missing(p)
    d = pd.read_csv(p)
    rows = []
    for r in d.itertuples():
        rows.append([r.app, r.calls, f"{r.client_share_median:.3f} (min {r.client_share_min:.3f})", r.relay_present,
                     r.flagged_low, r.flagged_tie, f"{r.down_byte_share_median:.2f}", f"{r.down_pkt_share_median:.2f}"])
    t1 = md(rows, ["app", "calls", "client share of packets, median", "calls with a relay in >= 95% of the client's share",
                   "flag: client < 95% of packets", "flag: unresolved tie", "downlink share of bytes", "downlink share of packets"])
    rows = []
    for r in d.itertuples():
        for unit, lab in (("bytes", "bytes/s vs label bitrate"), ("pkts", "packets/s vs label packet rate")):
            g = lambda k: f"{getattr(r, f'median_r_{unit}_{k}'):.2f} ({getattr(r, f'median_r_{unit}_{k}_best'):.2f})"
            rows.append([r.app, lab, g("down"), g("up"), g("combined"), f"{getattr(r, f'calls_{unit}_down_gt_up_best')}/{r.calls_with_label}",
                         f"{getattr(r, f'calls_{unit}_down_gt_combined_best')}/{r.calls_with_label}"])
    t2 = md(rows, ["app", "series", "downlink r, lag 0 (best lag)", "uplink r", "combined r", "calls downlink > uplink",
                   "calls downlink > combined"])
    return t1 + "\n\nMedian per-call Pearson correlation with the label (best lag searched over -5..+5):\n\n" + t2


def calib():
    p = R / "label_offset_calibration.csv"
    if not p.exists():
        return _missing(p)
    d = pd.read_csv(p)
    rows = [[r.app, r.series, r.calls, f"{r.median_offset:+.0f}", f"{r.mode_offset:+.0f}", f"{100 * r.share_at_mode:.0f}%",
             f"{100 * r.share_within_1_of_mode:.0f}%", f"{r.q25:+.0f} to {r.q75:+.0f}", r.distribution] for r in d.itertuples()]
    return md(rows, ["app", "matched series", "calls", "median offset (s)", "mode", "calls at mode", "within +-1 of mode",
                     "IQR", "distribution {offset: calls}"])


def onsetaudit():
    p = R / "onset_audit_corrected.csv"
    if not p.exists():
        return _missing(p)
    d = pd.read_csv(p)
    rows = [[r.app, r.labels, r.label_shift_s, r.calls, f"{r.hours:.2f}", r.onsets, r.calls_with_onset, f"{r.onsets_per_hour:.1f}"]
            for r in d.itertuples()]
    return md(rows, ["app", "labels", "label shift (s)", "calls", "hours", "onsets", "calls with an onset", "onsets/h"])


def _missing(p):
    return f"_({p} not generated yet)_"


def lag10():
    p = R / "lag_table_pm10.csv"
    if not p.exists():
        return _missing(p)
    d = pd.read_csv(p)
    bins = [("<= -6", lambda x: x <= -6), ("-5..-4", lambda x: (x >= -5) & (x <= -4)), ("-3", lambda x: x == -3),
            ("-2", lambda x: x == -2), ("-1", lambda x: x == -1), ("0", lambda x: x == 0), ("+1", lambda x: x == 1),
            ("+2", lambda x: x == 2), ("+3", lambda x: x == 3), ("+4..+5", lambda x: (x >= 4) & (x <= 5)),
            (">= +6", lambda x: x >= 6)]
    rows = []
    for (ds, app), g in d.groupby(["dataset", "app"]):
        x = g.best_lag.dropna()
        rows.append([ds, app, len(g), len(x)] + [int(f(x).sum()) for _, f in bins])
    return md(rows, ["dataset", "app", "calls", "calls with a lag"] + [b for b, _ in bins])


def tcdiag():
    p = R / "traffic_rule_diag_summary.json"
    if not p.exists():
        return _missing(p)
    s = json.loads(p.read_text())
    c = pd.read_csv(R / "traffic_rule_diag.csv")
    rows = [[app, v["valid_seconds"], v["distinct_scores"], v["seconds_at_0"], v["seconds_at_1"], f"{v['max_score']:.2f}",
             f"{v['top40_followed_by_onset_1_10s']} / {v['top40_in_calls_without_onset']} / {v['top40_distinct_calls']}"]
            for app, v in s.items()]
    t1 = md(rows, ["app", "valid seconds", "distinct scores", "seconds at score 0", "seconds at score 1", "max score",
                   "top-40 seconds: onset follows in 1-10 s / in a call with no onset / distinct calls"])
    rows = [[r.app, f"{r.quantile:.4f}", f"{r.threshold:.3f}", int(r.alarms), f"{int(r.warned)}/{int(r.onsets)}",
             f"{r.fa_per_hour:.1f}"] for r in c.itertuples()]
    t2 = md(rows, ["app", "score quantile", "threshold", "alarms", "warned / onsets", "FA/h"])
    return t1 + "\n\nPooled curve at the top score quantiles (h = 1):\n\n" + t2


def droptail():
    rows = []
    for app in ("meet", "teams"):
        pdt = R / f"cv_in_lab_{app}_droptail_headline.csv"
        if not pdt.exists():
            return _missing(pdt)
        m, d = pd.read_csv(R / f"cv_in_lab_{app}_headline.csv"), pd.read_csv(pdt)
        fm = pd.read_csv(R / f"cv_in_lab_{app}_fa_matched.csv")
        fd = pd.read_csv(R / f"cv_in_lab_{app}_droptail_fa_matched.csv")
        nd = json.loads((R / f"cv_in_lab_{app}_droptail_meta.json").read_text())["n_onsets"]
        nm = json.loads((R / f"cv_in_lab_{app}_meta.json").read_text())["n_onsets"]
        for h in (1, 3, 5):
            for me in ("traffic_change", "logreg", "random_forest", "hgb"):
                x = m[(m.rule == "valF1") & (m.h == h) & (m.method == me)].iloc[0]
                y = d[(d.rule == "valF1") & (d.h == h) & (d.method == me)].iloc[0]
                rx = fm[(fm.h == h) & (fm.method == me) & (fm.fa_budget == 20)].iloc[0]
                ry = fd[(fd.h == h) & (fd.method == me) & (fd.fa_budget == 20)].iloc[0]
                rows.append([app, h, me, f"{x.f1:.2f} [{x.f1_lo:.2f}, {x.f1_hi:.2f}]",
                             f"{y.f1:.2f} [{y.f1_lo:.2f}, {y.f1_hi:.2f}]", f"{y.fa_per_hour:.1f}",
                             f"{rx.recall:.2f}", f"{ry.recall:.2f}"])
        rows.append([app, "", f"onsets: {nm} -> {nd}", "", "", "", "", ""])
    return md(rows, ["app", "h (s)", "method", "F1, all onsets", "F1, tail onsets dropped (1 repeat)",
                     "FA/h, dropped", "recall@20 FA/h, all", "recall@20 FA/h, dropped"])


def estimator():
    rows = []
    for app in ("meet", "teams", "webex"):
        p = R / f"estimator_in_lab_{app}.csv"
        if not p.exists():
            return _missing(p)
        d = pd.read_csv(p)
        for r in d.itertuples():
            r20 = ("--" if pd.isna(getattr(r, "recall_at20", np.nan))
                   else f"{r.recall_at20:.2f} [{r.recall_at20_lo:.2f}, {r.recall_at20_hi:.2f}]")
            diff = "--" if r.method == "random_forest" else f"{r.f1_minus_rf:+.2f} [{r.f1_minus_rf_lo:+.2f}, {r.f1_minus_rf_hi:+.2f}]"
            rows.append([app, r.h, r.method, f"{int(r.warned)}/{int(r.events)}", int(r.false_alarms),
                         f"{r.f1:.2f} [{r.f1_lo:.2f}, {r.f1_hi:.2f}]", f"{r.fa_per_hour:.1f}", r20, diff])
        rows.append([app, "", f"regressor MAE {d.regressor_mae_fps.iloc[0]:.2f} fps", "", "", "", "", "", ""])
    return md(rows, ["app", "h (s)", "method", "warned / onsets", "false alarms", "F1", "FA/h", "recall@20 FA/h",
                     "F1 minus random forest"])


def featimp():
    p = R / "featimp_in_lab_meet_h1.csv"
    if not p.exists():
        return _missing(p)
    d = pd.read_csv(p)
    rows = []
    for r in d.itertuples():
        full = r.variant == "full"
        rows.append([r.model, r.variant, r.n_features, f"{r.f1:.2f} [{r.f1_lo:.2f}, {r.f1_hi:.2f}]",
                     "--" if full else f"{r.f1_drop:+.2f} [{r.f1_drop_lo:+.2f}, {r.f1_drop_hi:+.2f}]",
                     f"{r.recall_at20:.2f}",
                     "--" if full else f"{r.r20_drop:+.2f} [{r.r20_drop_lo:+.2f}, {r.r20_drop_hi:+.2f}]",
                     f"{r.fa_per_hour:.1f}"])
    return md(rows, ["model", "variant", "features (permuted or kept)", "F1", "F1 loss vs full", "recall@20 FA/h",
                     "recall@20 loss vs full", "FA/h"])


def transfer():
    p = R / "transfer.csv"
    if not p.exists():
        return _missing(p)
    d = pd.read_csv(p)
    meta = json.loads((R / "transfer_meta.json").read_text())
    rows = []
    for r in d.itertuples():
        ia = r.condition == "in-app"
        rows.append([r.target, r.h, r.model, r.condition, f"{int(r.warned)}/{int(r.events)}",
                     f"{r.f1:.2f} [{r.f1_lo:.2f}, {r.f1_hi:.2f}]", f"{r.fa_per_hour:.1f}",
                     "--" if ia else f"{r.f1_vs_inapp:+.2f} [{r.f1_vs_inapp_lo:+.2f}, {r.f1_vs_inapp_hi:+.2f}]",
                     f"{r.recall_at20:.2f} [{r.recall_at20_lo:.2f}, {r.recall_at20_hi:.2f}]",
                     "--" if ia else f"{r.r20_vs_inapp:+.2f} [{r.r20_vs_inapp_lo:+.2f}, {r.r20_vs_inapp_hi:+.2f}]"])
    nv = meta["naive_overlap_removed"]
    head = (f"Naive leakage removal (train on every source-app call, drop target calls whose profile was in training) "
            f"would remove {nv['meet->teams']} Teams test calls (Meet -> Teams) and {nv['teams->meet']} Meet test calls "
            f"(Teams -> Meet). With folds built over the union of profiles it removes {meta['removed_with_union_folds']}.\n\n")
    return head + md(rows, ["target app", "h (s)", "model", "condition", "warned / onsets", "F1", "FA/h", "F1 vs in-app",
                            "recall@20 FA/h", "recall@20 vs in-app"])


def altlabels():
    p = R / "alt_labels_counts.csv"
    if not p.exists():
        return _missing(p)
    d = pd.read_csv(p)
    rows = []
    for r in d.itertuples():
        if r.label == "any of the three":
            rows.append([r.app, r.label, int(r.calls), "", "", int(r.calls_with_onset), "", ""])
            continue
        w = "" if pd.isna(r.onsets_within3s_of_an_fps_onset) else int(r.onsets_within3s_of_an_fps_onset)
        rows.append([r.app, r.label, int(r.calls), f"{r.hours:.2f}", int(r.onsets), int(r.calls_with_onset),
                     f"{r.onsets_per_hour:.2f}", w])
    return md(rows, ["app", "label series", "calls", "hours", "onsets", "calls with an onset", "onsets/h",
                     "onsets within 3 s of an fps onset"])


def profiles():
    p = R / "profiles_fields.csv"
    if not p.exists():
        return _missing(p)
    d = pd.read_csv(p)
    rows = [[r.field, int(r.min), f"{r.median:.0f}", int(r.max), int(r.n_unique), f"{100 * r.frac_zero:.0f}%",
             f"{r.rho_down_kbps_mean:+.2f}", f"{r.rho_fps_median:+.2f}", f"{r.rho_onsets:+.2f}", f"{r.rho_n_sec:+.2f}"]
            for r in d.itertuples()]
    return md(rows, ["field", "min", "median", "max", "distinct", "zero", "rho with mean downlink kbps",
                     "rho with median fps", "rho with onset count", "rho with call length"])


def impsplit():
    p, q = R / "percall_inapp_h1.csv", R / "profiles_decoded.csv"
    if not (p.exists() and q.exists()):
        return _missing(p)
    pc = pd.read_csv(p)
    pr = pd.read_csv(q)[["call_id", "f1", "f3", "f5"]]
    pc = pc[pc.model == "random_forest"].merge(pr, on="call_id")
    rows = []
    for app, g in pc.groupby("app"):
        groups = [("all", g)]
        for col, name in (("f1", "throughput field f1"), ("f3", "latency field f3")):
            q1, q2 = g[col].quantile([1 / 3, 2 / 3])
            groups += [(f"{name} low (<= {q1:.0f})", g[g[col] <= q1]),
                       (f"{name} mid", g[(g[col] > q1) & (g[col] <= q2)]),
                       (f"{name} high (> {q2:.0f})", g[g[col] > q2])]
        groups += [("loss field f5 = 0", g[g.f5 == 0]), ("loss field f5 > 0", g[g.f5 > 0])]
        for name, x in groups:
            ev, w, fa, hr = x.events.sum(), x.warned.sum(), x.false_alarms.sum(), x.hours.sum()
            rows.append([app, name, len(x), int(ev), f"{ev / hr:.1f}" if hr else "--", f"{int(w)}/{int(ev)}",
                         f"{w / ev:.2f}" if ev else "--", f"{fa / hr:.1f}" if hr else "--"])
    return md(rows, ["app", "profile group", "calls", "onsets", "onsets per monitored hour", "warned / onsets",
                     "recall", "FA/h"])


def section(text, header):
    m = re.search(r"^## " + re.escape(header) + r"\s*$", text, re.M)
    if not m:
        return f"_(section '{header}' not found)_"
    rest = text[m.end():]
    n = re.search(r"^## ", rest, re.M)
    return (rest[: n.start()] if n else rest).strip()


def main():
    tables = (R / "tables_cv.md").read_text()
    tpl = TEMPLATE.read_text()

    def repl(m):
        key = m.group(1).strip()
        if key == "audit":
            return audit()
        if key == "duration":
            return duration()
        if key == "sweep":
            return sweep()
        if key == "lag":
            return lag()
        simple = dict(dircheck=dircheck, calib=calib, onsetaudit=onsetaudit, lag10=lag10, tcdiag=tcdiag, droptail=droptail, estimator=estimator, featimp=featimp,
                      transfer=transfer, altlabels=altlabels, profiles=profiles, impsplit=impsplit)
        if key in simple:
            return simple[key]()
        if key == "variants":
            return section(tables, "Feature-variant comparison")
        if key == "shiftsens":
            return section(tables, "Label-shift sensitivity")
        if key.startswith("leadcdf:"):
            return leadcdf(key.split(":", 1)[1])
        if key.startswith("section:"):
            return section(tables, key.split(":", 1)[1])
        return f"_(unknown placeholder {key})_"

    out = re.sub(r"\{\{([^}]+)\}\}", repl, tpl)
    OUT.write_text(out, encoding="utf-8")
    print(f"wrote {OUT} ({len(out.splitlines())} lines)")


if __name__ == "__main__":
    main()
