"""Build FINAL_REPORT.md from report_src/FINAL_REPORT.template.md.

Placeholders {{name}} are replaced by tables generated from the saved result files, so no table in the
report is typed by hand (ground rule 5). Prose numbers in the template are written by hand and must be
checked against the tables after every rerun.

  {{audit}} {{duration}} {{sweep}} {{lag}} {{lag10}} {{shiftsens}} {{tcdiag}} {{droptail}} {{estimator}}
  {{featimp}} {{transfer}} {{altlabels}} {{profiles}} {{impsplit}} {{leadshares}} {{leadshares_fa20}}
  {{multidraw}} {{multidraw_h3}} {{multidraw_h5}} {{multidraw_leads}} {{multidraw_leads_fa20}}   (mean across fold draws)
  {{leadcdf:<app>}}          lead-time table for in_lab <app> (calibrated shift)
  {{section:<header text>}}  a section of results/tables_cv.md (header line removed)

Protocol v2 (this copy): every table goes through md(); a row whose first cell is an app with fewer than
Q.MIN_CALLS_WITH_ONSET (20) calls containing an onset at the primary setting (05 meta `calls_with_onset`) is
DESCRIPTIVE -- CIs are removed, difference / comparison columns are blanked (no ranking), the app is marked
"(descriptive)" and a note is added under the table. Lead-time tables report delivered warning
(t - s - 1 - 0.083 s) against the validation-calibrated random control vr_.

Usage: python 07_build_report.py
"""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

import qoe_common as Q

R = Path("results")
FROZEN = Path("../archive/results_frozen_combined")      # original-pipeline results (both directions mixed, original labels)
CAL = json.loads((R / "calibration.json").read_text())["label_shift_s"] if (R / "calibration.json").exists() else {}


def rpath(name):
    """Prefer the corrected-pipeline file in results/, fall back to the frozen original-pipeline one."""
    return R / name if (R / name).exists() else FROZEN / name
TEMPLATE = Path("../v1/report_src/FINAL_REPORT.template.md")      # the v1 template; v2 prose not written yet
OUT = Path("FINAL_REPORT_v2.md")


APPS = ("meet", "teams", "webex")
CI_RE = re.compile(r" \[[^\]]*\]")
RANK_RE = re.compile(r"minus|difference|vs |loss|drop", re.I)


def calls_with_onset(app):
    """Calls with an onset at the primary setting (calibrated shift), from the 05 meta; None if unknown."""
    p = R / f"cv_in_lab_{app}_shift{CAL.get(app, 1)}_meta.json"
    return json.loads(p.read_text()).get("calls_with_onset") if p.exists() else None


def descriptive_apps():
    return {a for a in APPS if Q.is_descriptive(calls_with_onset(a))}


def md(rows, header):
    """Markdown table. Rows whose first cell is a descriptive app: CIs removed, comparison columns blanked."""
    desc, rank_cols = descriptive_apps(), [i for i, h in enumerate(header) if RANK_RE.search(str(h))]
    out_rows, flagged = [], set()
    for r in rows:
        r = list(r)
        if r and str(r[0]) in desc:
            flagged.add(str(r[0]))
            r = [CI_RE.sub("", str(c)) for c in r]
            for i in rank_cols:
                r[i] = "--"
            r[0] = f"{r[0]} (descriptive)"
        out_rows.append(r)
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    text = "\n".join(out + ["| " + " | ".join(map(str, r)) + " |" for r in out_rows])
    if flagged:
        text += ("\n\n_" + ", ".join(sorted(flagged)) + f": fewer than {Q.MIN_CALLS_WITH_ONSET} calls contain an onset "
                 f"({', '.join(f'{a} {calls_with_onset(a)}' for a in sorted(flagged))}); descriptive -- counts and "
                 "point estimates only, no CI, no ranking._")
    return text


def audit():
    a = pd.read_csv(rpath("audit_table.csv"))
    rows = [[r.dataset, r.app, int(r.calls_listed), int(r.calls_loaded), f"{r.hours:.2f}",
             int(r.events), int(r.calls_with_event)] for r in a.itertuples()]
    return md(rows, ["dataset", "app", "calls listed", "calls loaded", "hours", "events", "calls with event"])


def duration():
    p = pd.read_csv(rpath("audit_per_call.csv"))
    rows = []
    for (ds, app), g in p.groupby(["dataset", "app"]):
        s = g["seconds"]
        rows.append([ds, app, len(g), f"{s.median():.0f}", f"{100 * (s >= 20).mean():.1f}%", f"{100 * (s >= 30).mean():.1f}%",
                     f"{s.max():.0f}"])
    return md(rows, ["dataset", "app", "calls", "median s", "% calls >= 20 s", "% calls >= 30 s", "max s"])


def sweep():
    s = pd.read_csv(rpath("threshold_sweep.csv")).set_index(["variant", "app"])
    order = list(dict.fromkeys(s.index.get_level_values(0)))
    rows = [[v] + [f"{int(s.loc[(v, a), 'events'])} ({int(s.loc[(v, a), 'calls_with_event'])}), "
                   f"{s.loc[(v, a), 'events_per_hour']:.1f}/h" for a in ("meet", "teams", "webex")] for v in order]
    return md(rows, ["variant", "Meet onsets (calls with one), per hour", "Teams", "Webex"])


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
    for app in ("meet", "teams", "webex"):
        t = f"in_lab_{app}" + (f"_shift{CAL.get(app, 0)}" if CAL.get(app, 0) else "")
        pdt = R / f"cv_{t}_droptail_headline.csv"
        if not pdt.exists():
            return _missing(pdt)
        m, d = pd.read_csv(R / f"cv_{t}_headline.csv"), pd.read_csv(pdt)
        fm = pd.read_csv(R / f"cv_{t}_fa_matched.csv")
        fd = pd.read_csv(R / f"cv_{t}_droptail_fa_matched.csv")
        nd = json.loads((R / f"cv_{t}_droptail_meta.json").read_text())["n_onsets"]
        nm = json.loads((R / f"cv_{t}_meta.json").read_text())["n_onsets"]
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


def f2(x):
    return "--" if pd.isna(x) else f"{x:.2f}"


def _dw(r, x):
    """n/N, share [CI] (vr_ share) of onsets warned with delivered warning >= x s (delivered_shares_<app>.csv)."""
    return (f"{r[f'n_ge{x}']:.0f}/{r.onsets} = {r[f'share_ge{x}']:.2f} [{r[f'share_ge{x}_lo']:.2f}, "
            f"{r[f'share_ge{x}_hi']:.2f}]")


def _share(r, x, ci=True):
    v = r.get(f"ge{x}", np.nan)
    if pd.isna(v):
        return "--"
    s = f"{v:.2f}"
    if ci and not pd.isna(r.get(f"ge{x}_lo", np.nan)):
        s += f" [{r[f'ge{x}_lo']:.2f}, {r[f'ge{x}_hi']:.2f}]"
    return s + f" ({r[f'ge{x}_random']:.2f})"


def leadshares(rule="valF1"):
    """Delivered warning per app, method and h (20_lead_impairment.py), against the vr_ control."""
    rows = []
    for app in APPS:
        p = R / f"delivered_shares_{app}.csv"
        if not p.exists():
            return _missing(p)
        d = pd.read_csv(p)
        for h in sorted(d.h.unique()):
            for m in ("random_forest", "hgb", "logreg", "traffic_change"):
                q = d[(d.rule == rule) & (d.method == m) & (d.h == h)]
                c = d[(d.rule == rule) & (d.method == f"vr_{m}") & (d.h == h)]
                if q.empty:
                    continue
                r = q.iloc[0]
                cells = [app, h, m, f"{r.warned:.0f}/{r.onsets}", f2(r.median_delivered_s)]
                for x in Q.DW_SHARES:
                    cells.append(_dw(r, x) + ("" if c.empty else f" ({c.iloc[0][f'share_ge{x}']:.2f})"))
                    cells.append("--" if pd.isna(r.get(f"share_ge{x}_minus_vr", np.nan)) else
                                 f"{r[f'share_ge{x}_minus_vr']:+.2f} [{r[f'share_ge{x}_minus_vr_lo']:+.2f}, "
                                 f"{r[f'share_ge{x}_minus_vr_hi']:+.2f}]")
                rows.append(cells)
    hdr = ["app", "h (s)", "method", "warned n/N", "median delivered warning (s)"]
    for x in Q.DW_SHARES:
        hdr += [f"delivered >= {x} s: n/N = share [CI] (vr_ share)", f">= {x} s: method minus vr_"]
    return md(rows, hdr)


def _md_load(app):
    p = R / f"multidraw_{app}.csv"
    if not p.exists():
        return None
    d = pd.read_csv(p)
    return {(r.kind, r.rule, r.method, int(r.h), r.metric): r for r in d.itertuples()}


def _mr(r, ci=True, digits=2):
    """mean (range) [CI] of a multidraw row."""
    f = f"{{:.{digits}f}}"
    s = f"{f.format(r.mean)} ({f.format(r.min)}-{f.format(r.max)})"
    return s + (f" [{f.format(r.ci_lo)}, {f.format(r.ci_hi)}]" if ci else "")


def multidraw(h=1):
    rows = []
    for app in ("meet", "teams", "webex"):
        D = _md_load(app)
        if D is None:
            return _missing(R / f"multidraw_{app}.csv")
        for m in ("random_forest", "hgb", "logreg", "traffic_change", "random"):
            k = ("thr", "valF1", m, h)
            if k + ("f1",) not in D:
                continue
            vr = ("thr", "valF1", f"vr_{m}", h, "f1")
            rows.append([app, m, _mr(D[k + ("f1",)]), _mr(D[k + ("recall",)], ci=False),
                         _mr(D[k + ("fa_per_hour",)], ci=False, digits=1),
                         _mr(D[("curve", "oracle", m, h, "recall_at20")]),
                         "--" if m == "random" or vr not in D else _mr(D[vr], ci=False),
                         "--" if m == "random" else _mr(D[("thr", "valF1", f"rm_{m}", h, "f1")], ci=False)])
    return md(rows, ["app", "method", "F1: mean (range) [95% CI]", "recall: mean (range)", "FA/h: mean (range)",
                     "recall @ 20 FA/h: mean (range) [95% CI]", "vr_ random F1 (primary): mean (range)",
                     "rm_ random F1: mean (range)"])


def multidraw_leads(rule="valF1"):
    rows = []
    for app in ("meet", "teams", "webex"):
        D = _md_load(app)
        if D is None:
            return _missing(R / f"multidraw_{app}.csv")
        for h in (1, 3, 5):
            for m in ("random_forest", "hgb", "logreg", "traffic_change"):
                if ("dw", rule, m, h, "ge3") not in D:
                    continue
                cells = []
                for x in Q.DW_SHARES:
                    r, q = D[("dw", rule, m, h, f"ge{x}")], D[("dw", rule, f"vr_{m}", h, f"ge{x}")]
                    cells.append(f"{_mr(r)} ({q.mean:.2f})")
                rows.append([app, h, m, _mr(D[("thr", rule, m, h, "fa_per_hour")], ci=False, digits=1)] + cells)
    return md(rows, ["app", "h (s)", "method", "FA/h: mean (range)"] +
              [f"delivered >= {x} s: mean (range) [CI] (vr_)" for x in Q.DW_SHARES])


def _md_dir(d, app):
    p = d / f"multidraw_{app}.csv"
    if not p.exists():
        return None
    x = pd.read_csv(p)
    return {(r.kind, r.rule, r.method, int(r.h), r.metric): r for r in x.itertuples()}


def _mm(m, lo, hi, a, b, digits=2, sign=False):
    f = f"{{:{'+' if sign else ''}.{digits}f}}"
    s = f"{f.format(m)} ({f.format(a)} to {f.format(b)})" if sign else f"{f.format(m)} ({f.format(a)}-{f.format(b)})"
    return s + ("" if pd.isna(lo) else f" [{f.format(lo)}, {f.format(hi)}]")


def md_shifts():
    rows = []
    dirs = {0: R / "md_shift0", 1: R, 2: R / "md_shift2"}
    for app in ("meet", "teams", "webex"):
        D = {s: _md_dir(d, app) for s, d in dirs.items()}
        if any(v is None for v in D.values()):
            return _missing(R / "md_shift0")
        for h in (1, 3, 5):
            for m in ("random_forest", "hgb", "logreg"):
                cells = [_mr(D[s][("thr", "valF1", m, h, "f1")]) for s in (0, 1, 2)]
                r20 = " / ".join(f"{D[s][('curve', 'oracle', m, h, 'recall_at20')].mean:.2f}" for s in (0, 1, 2))
                rows.append([app, h, m] + cells + [r20])
    return md(rows, ["app", "h (s)", "method", "F1, shift 0: mean (range) [CI]", "shift 1 (calibrated)", "shift 2",
                     "recall @ 20 FA/h, shift 0 / 1 / 2 (means)"])


def md_variants():
    rows = []
    dirs = {"down": R, "up": R / "md_up", "both": R / "md_both"}
    for app in ("meet", "teams", "webex"):
        D = {v: _md_dir(d, app) for v, d in dirs.items()}
        if any(v is None for v in D.values()):
            return _missing(R / "md_up")
        for h in (1, 3, 5):
            for m in ("random_forest", "hgb", "logreg"):
                cells = [_mr(D[v][("thr", "valF1", m, h, "f1")]) for v in dirs]
                r20 = " / ".join(f"{D[v][('curve', 'oracle', m, h, 'recall_at20')].mean:.2f}" for v in dirs)
                rows.append([app, h, m] + cells + [r20])
    return md(rows, ["app", "h (s)", "method", "F1, downlink: mean (range) [CI]", "uplink only", "both",
                     "recall @ 20 FA/h, down / up / both (means)"])


def md_estimator():
    rows = []
    for app in ("meet", "teams", "webex"):
        p = R / f"estimator_md_{app}.csv"
        if not p.exists():
            return _missing(p)
        d = pd.read_csv(p)
        for r in d.itertuples():
            r20 = "--" if pd.isna(getattr(r, "r20_mean", np.nan)) else _mm(r.r20_mean, r.r20_ci_lo, r.r20_ci_hi, r.r20_min, r.r20_max)
            dif = "--" if r.method == "random_forest" else _mm(r.f1_minus_rf_mean, r.f1_minus_rf_ci_lo, r.f1_minus_rf_ci_hi,
                                                             r.f1_minus_rf_min, r.f1_minus_rf_max, sign=True)
            rows.append([app, r.h, r.method, _mm(r.f1_mean, r.f1_ci_lo, r.f1_ci_hi, r.f1_min, r.f1_max),
                         f"{r.fa_mean:.1f} ({r.fa_min:.1f}-{r.fa_max:.1f})", r20, dif])
        rows.append([app, "", f"regressor MAE {d.mae_mean.iloc[0]:.2f} fps ({d.mae_min.iloc[0]:.2f}-{d.mae_max.iloc[0]:.2f})",
                     "", "", "", ""])
    return md(rows, ["app", "h (s)", "method", "F1: mean (range) [CI]", "FA/h: mean (range)", "recall @ 20 FA/h",
                     "F1 minus random forest: mean (range across draws) [CI]"])


def md_transfer():
    p = R / "transfer_md.csv"
    if not p.exists():
        return _missing(p)
    d = pd.read_csv(p)
    rows = []
    for r in d.itertuples():
        ia = r.condition == "in-app"
        rows.append([r.target, r.h, r.model, r.condition, _mm(r.f1_mean, r.f1_ci_lo, r.f1_ci_hi, r.f1_min, r.f1_max),
                     f"{r.fa_mean:.1f}",
                     "--" if ia else _mm(r.f1_vs_inapp_mean, r.f1_vs_inapp_ci_lo, r.f1_vs_inapp_ci_hi, r.f1_vs_inapp_min,
                                         r.f1_vs_inapp_max, sign=True),
                     _mm(r.r20_mean, r.r20_ci_lo, r.r20_ci_hi, r.r20_min, r.r20_max),
                     "--" if ia else _mm(r.r20_vs_inapp_mean, r.r20_vs_inapp_ci_lo, r.r20_vs_inapp_ci_hi,
                                         r.r20_vs_inapp_min, r.r20_vs_inapp_max, sign=True)])
    return md(rows, ["target app", "h (s)", "model", "condition", "F1: mean (range) [CI]", "FA/h (mean)",
                     "F1 vs in-app", "recall @ 20 FA/h", "recall @ 20 vs in-app"])


def md_featimp():
    p = R / "featimp_md_in_lab_meet_h1.csv"
    if not p.exists():
        return _missing(p)
    d = pd.read_csv(p)
    rows = []
    for r in d.itertuples():
        full = r.variant == "full"
        rows.append([r.model, r.variant, r.n_features, _mm(r.f1_mean, r.f1_ci_lo, r.f1_ci_hi, r.f1_min, r.f1_max),
                     "--" if full else _mm(r.f1_loss_mean, r.f1_loss_ci_lo, r.f1_loss_ci_hi, r.f1_loss_min, r.f1_loss_max, sign=True),
                     f"{r.r20_mean:.2f}",
                     "--" if full else _mm(r.r20_loss_mean, r.r20_loss_ci_lo, r.r20_loss_ci_hi, r.r20_loss_min, r.r20_loss_max, sign=True)])
    return md(rows, ["model", "variant", "features (permuted or kept)", "F1: mean (range) [CI]",
                     "F1 loss vs full: mean (range) [CI]", "recall @ 20 FA/h (mean)", "recall @ 20 loss vs full"])


def md_impsplit():
    rows = []
    for app in ("meet", "teams", "webex"):
        p = R / f"impairment_split_md_{app}.csv"
        if not p.exists():
            return _missing(p)
        d = pd.read_csv(p)
        d = d[(d.h == 1) & (d.rule == "valF1") & (d.method == "random_forest")]
        for _, r in d.iterrows():
            level = re.sub(r"\d+(\.\d+)?e\+\d+", lambda m: f"{float(m.group(0)):.0f}", str(r.level))
            cell = lambda x: "--" if pd.isna(r.get(f"ge{x}_mean", np.nan)) else \
                f"{r[f'ge{x}_mean']:.2f} ({r[f'ge{x}_min']:.2f}-{r[f'ge{x}_max']:.2f}) ({r[f'ge{x}_random_mean']:.2f})"
            rows.append([app, r.family, level, int(r.calls), int(r.onsets), cell(0), cell(3), cell(5)])
    return md(rows, ["app", "split", "cell", "calls", "onsets", "warned (delivered >= 0 s): mean (range) (rm_ random)",
                     "delivered >= 3 s", "delivered >= 5 s"])


def impsplit():
    rows = []
    for app in ("meet", "teams", "webex"):
        p = R / f"impairment_split_{app}.csv"
        if not p.exists():
            return _missing(p)
        d = pd.read_csv(p)
        d = d[(d.h == 1) & (d.rule == "valF1") & (d.method == "random_forest")]
        for _, r in d.iterrows():
            level = re.sub(r"\d+(\.\d+)?e\+\d+", lambda m: f"{float(m.group(0)):.0f}", str(r.level))
            rows.append([app, r.family, level, int(r.calls), int(r.onsets),
                         "--" if pd.isna(r.fa_per_hour) else f"{r.fa_per_hour:.1f}",
                         _share(r, 0), _share(r, 3), _share(r, 5),
                         "--" if pd.isna(r.get("median_delivered_s", np.nan)) else f"{r.median_delivered_s:.1f}"])
    return md(rows, ["app", "split", "cell", "calls", "onsets", "FA/h", "warned, delivered >= 0 s (rm_ random)",
                     "delivered >= 3 s", "delivered >= 5 s", "median delivered warning s"])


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
                      transfer=transfer, altlabels=altlabels, profiles=profiles, impsplit=impsplit,
                      leadshares=leadshares, leadshares_fa20=lambda: leadshares("fa20"),
                      multidraw=multidraw, multidraw_h3=lambda: multidraw(3), multidraw_h5=lambda: multidraw(5),
                      multidraw_leads=multidraw_leads, multidraw_leads_fa20=lambda: multidraw_leads("fa20"),
                      md_shifts=md_shifts, md_variants=md_variants, md_estimator=md_estimator,
                      md_transfer=md_transfer, md_featimp=md_featimp, md_impsplit=md_impsplit)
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
