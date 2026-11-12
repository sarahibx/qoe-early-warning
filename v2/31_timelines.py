"""Annotated timelines (PROTOCOL_V2.md section 9, step 6): what the observer saw, when it decided, when the alarm was
emitted, when the onset began and when persistence confirmed it, for selected warned onsets, late warnings, missed
onsets and false alarms.

Recomputes fold draw 0 of the main grid for one app and setting: the same RTP-eligible calls in manifest order, the
same folds (seed 2000), the same random forest, threshold rule (default fa10, chosen on the validation fold) and
label-free alarm policy, so the alarms are those behind results/main. As a check, the totals over all test calls
are printed next to the draw-0 row of results/main/cv_..._draw0_headline.csv; they must agree.

Each panel, for one call: received fps (label, shifted +1 s) with the onset threshold 0.6 x baseline; downlink
packets per second and iat_std; the random-forest score with the threshold; alarms (filled = credited, open =
false, grey = during an episode); for a credited onset t with alarm at row s: the feature lookback [s-10, s], the
decision time (end of row s), the alarm emission (decision + 0.083 s), the credited window [s+h+1, s+11], the onset
t and the persistence confirmation (end of second t+1), and the delivered warning.

Usage (from v2/): python 31_timelines.py --manifest ../manifest.csv --cache <dir> --app meet [--setting ipudp]
Outputs: results/main/timelines_<app>_<setting>.png, timelines_<app>_<setting>.csv (every onset and false alarm)
"""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

import cv_helpers as H
import qoe_common as Q

cv = H.cv


def build(a):
    Q.set_protocol(label="received", window="corrected", setting=a.setting)
    man = Q.read_manifest(a.manifest)
    man = man[(man.app == a.app) & (man.dataset == "in_lab")].reset_index(drop=True)
    calls, _ = Q.load_all(man, a.cache, variant="down", setting=a.setting)
    el = pd.read_csv(Path(__file__).with_name("results") / "rtp" / "rtp_calls.csv")
    ok = set(el.loc[el["eligible"].astype(str) == "True", "call_id"])
    calls = [c for c in calls if c.call_id in ok]
    key_of = {r["call_id"]: cv.group_key(r, "profile") for _, r in man.iterrows()}
    cols = list(calls[0].X.columns) if a.setting == "rtp" else [c for c in calls[0].X.columns if not c.startswith("rtp_")]
    base, ge = {}, {}
    for c in calls:
        fps = Q.shift_labels(c.fps, 1)
        on, en, _, bs = Q.detect_events_ext(fps)
        v = Q.valid_mask_recover(fps, on, en, bs)
        base[c.call_id] = dict(X=c.X[cols].to_numpy(float), v=v, on=on, en=en, bs=bs, n=len(c.fps), fps=fps,
                               ep=Q.episode_mask(fps, on, en, bs), pkts=c.X["pkts"].to_numpy(float),
                               iat=c.X["iat_std"].to_numpy(float) * 1000, key=key_of[c.call_id])
        ge[key_of[c.call_id]] = ge.get(key_of[c.call_id], 0) + len(on)
    return [c.call_id for c in calls], base, ge


def scores_draw0(cids, base, ge, h, rule):
    """Draw 0 exactly as 05_cv_eval.run_repeat(0, ...): folds, training rows, model, validation threshold."""
    rng = np.random.default_rng(2000)
    folds = cv.make_folds(ge, rng, cv.K)
    k_of = {g: i for i, f in enumerate(folds) for g in f}
    fold_of = {c: k_of[base[c]["key"]] for c in cids}
    Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], h, Q.LEAD_MAX_S) for c in cids}
    sc, thr_of = {}, {}
    for k in range(cv.K):
        te = [c for c in cids if fold_of[c] == k]
        va = [c for c in cids if fold_of[c] == (k + 1) % cv.K]
        tr = [c for c in cids if fold_of[c] not in (k, (k + 1) % cv.K)]
        m = RandomForestClassifier(n_estimators=200, min_samples_leaf=5, class_weight="balanced_subsample",
                                   n_jobs=-1, random_state=0)
        m.fit(np.concatenate([base[c]["X"][base[c]["v"]] for c in tr]),
              np.concatenate([Y[c][base[c]["v"]] for c in tr]))
        for c in va + te:
            sc.setdefault(k, {})[c] = m.predict_proba(base[c]["X"])[:, 1]
        thr = H.fold_thresholds(sc[k], base, va, h, rules=(rule,))[rule]
        for c in te:
            thr_of[c] = (thr, sc[k][c])
    return thr_of


def events_table(cids, base, thr_of, h):
    rows, parts = [], []
    for c in cids:
        d = base[c]
        thr, s = thr_of[c]
        fired = Q.alarm_list(s, thr)
        p = Q.score_call(fired, d["on"], d["v"], h)
        parts.append(p)
        credited = {}
        for t, lead in zip(d["on"], p["onset_leads"]):
            row = dict(call_id=c, kind="onset", t=int(t), alarm_row=None, delivered_s=None)
            if lead is not None:
                s_ = int(t - lead)
                credited[s_] = t
                row.update(alarm_row=s_, delivered_s=round(t - s_ - 1 - Q.PROCESSING_S, 3))
            rows.append(row)
        for s_ in fired:
            if int(s_) in credited:
                continue
            rows.append(dict(call_id=c, kind="deg_alarm" if not d["v"][s_] else "false_alarm", t=None,
                             alarm_row=int(s_), delivered_s=None))
    return pd.DataFrame(rows), Q.aggregate(parts)


def panel(ax3, c, d, thr, s, fired, ev, h, title):
    ax1, ax2 = ax3
    n = d["n"]
    x = np.arange(n)
    ax1.plot(x, d["fps"], color="#222", lw=1.3, label="received fps (label)")
    ax1.plot(x, 0.6 * d["bs"], color="#D55E00", lw=0.9, ls="--", label="0.6 x baseline")
    for a_, b_ in zip(*np.nonzero(np.diff(np.r_[0, d["ep"].astype(int), 0]) != 0)[0].reshape(-1, 2).T):
        ax1.axvspan(a_, b_, color="#D55E00", alpha=0.08, lw=0)
    ax1.set_ylabel("fps")
    ax1b = ax1.twinx()
    ax1b.plot(x + 0.5, d["pkts"], color="#0072B2", lw=0.8, alpha=0.7)
    ax1b.set_ylabel("downlink pkts/s", color="#0072B2", fontsize=7)
    ax2.plot(x + 1, s, color="#009E73", lw=1.1, label="RF score (at decision time)")
    ax2.axhline(thr, color="#009E73", ls=":", lw=0.9)
    ax2b = ax2.twinx()
    ax2b.plot(x + 0.5, d["iat"], color="#7f7f7f", lw=0.8, alpha=0.8)
    ax2b.set_ylabel("iat_std (ms)", color="#7f7f7f", fontsize=7)
    for _, e in ev.iterrows():
        if e.kind == "onset":
            t = e.t
            ax1.axvline(t, color="#D55E00", lw=1.2)
            ax1.axvspan(t, t + 2, color="#D55E00", alpha=0.18, lw=0)            # onset second + confirmation
            if e.alarm_row is not None and not pd.isna(e.alarm_row):
                s_ = int(e.alarm_row)
                for ax in (ax1, ax2):
                    ax.axvspan(s_ - 10, s_ + 1, color="#0072B2", alpha=0.06, lw=0)   # feature lookback
                    ax.axvspan(s_ + h + 1, s_ + 12, ymin=0, ymax=0.06, color="#E69F00", alpha=0.8, lw=0)
                ax2.plot(s_ + 1 + Q.PROCESSING_S, s[s_], "o", color="#009E73", ms=6)
                ax1.annotate("", xy=(t, ax1.get_ylim()[1] * 0.92), xytext=(s_ + 1 + Q.PROCESSING_S, ax1.get_ylim()[1] * 0.92),
                             arrowprops=dict(arrowstyle="<->", color="#009E73", lw=1))
                ax1.text((s_ + 1 + t) / 2, ax1.get_ylim()[1] * 0.95, f"{e.delivered_s:.1f} s", ha="center",
                         fontsize=7, color="#009E73")
        elif e.kind in ("false_alarm", "deg_alarm"):
            s_ = int(e.alarm_row)
            ax2.plot(s_ + 1 + Q.PROCESSING_S, s[s_], "o", mfc="none" if e.kind == "false_alarm" else "#bbb",
                     mec="#009E73" if e.kind == "false_alarm" else "#999", ms=6)
    ax1.set_title(title, fontsize=8, loc="left")
    ax2.set_xlabel("seconds since the call's stats start (t0)")
    ax2.set_ylim(0, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--app", default="meet")
    ap.add_argument("--setting", choices=["ipudp", "rtp"], default="ipudp")
    ap.add_argument("--h", type=int, default=1)
    ap.add_argument("--rule", default="fa10")
    ap.add_argument("--out", default="results/main")
    ap.add_argument("--seed", type=int, default=7, help="seed for picking the example calls")
    a = ap.parse_args()
    out = Path(a.out)
    cids, base, ge = build(a)
    thr_of = scores_draw0(cids, base, ge, a.h, a.rule)
    ev, agg = events_table(cids, base, thr_of, a.h)
    tag = f"{a.app}_{a.setting}"
    ev.to_csv(out / f"timelines_{tag}.csv", index=False)
    ref = out / f"cv_in_lab_{a.app}_shift1_{'rtp' if a.setting == 'rtp' else 'rtpcalls'}_draw0_headline.csv"
    check = dict(events=agg["events"], warned=agg["warned"], false_alarms=agg["false_alarms"])
    if ref.exists():
        r = pd.read_csv(ref)
        r = r[(r.rule == a.rule) & (r.method == "random_forest") & (r.h == a.h)].iloc[0]
        check.update(ref_events=int(r.events), ref_warned=int(r.warned), ref_false_alarms=int(r.false_alarms))
        check["agrees_with_main_grid"] = (check["events"], check["warned"], check["false_alarms"]) == \
                                         (check["ref_events"], check["ref_warned"], check["ref_false_alarms"])
    print("check against results/main draw 0:", check, flush=True)

    # pick examples: two warned >= 3 s, one warned < 3 s, one missed onset, one false alarm (fixed seed)
    rng = np.random.default_rng(a.seed)
    on = ev[ev.kind == "onset"]
    groups = [("warned >= 3 s", on[on.delivered_s.notna() & (on.delivered_s >= 3)], 2),
              ("warned < 3 s", on[on.delivered_s.notna() & (on.delivered_s < 3)], 1),
              ("missed onset", on[on.delivered_s.isna()], 1),
              ("false alarm", ev[ev.kind == "false_alarm"], 1)]
    picks = []
    for label, df, k in groups:
        cs = list(dict.fromkeys(df.call_id))
        for c in rng.choice(cs, size=min(k, len(cs)), replace=False) if cs else []:
            picks.append((label, c))
    fig, axes = plt.subplots(2 * len(picks), 1, figsize=(10, 2.6 * len(picks)), sharex=False,
                             gridspec_kw=dict(height_ratios=[1.3, 1] * len(picks)))
    for i, (label, c) in enumerate(picks):
        d = base[c]
        thr, s = thr_of[c]
        panel(axes[2 * i:2 * i + 2], c, d, thr, s, Q.alarm_list(s, thr), ev[ev.call_id == c], a.h,
              f"{label}: {c.split('chrome-')[-1]}   ({a.setting}, RF, h = {a.h}, threshold {a.rule} on validation)")
    fig.suptitle(f"Annotated timelines, {a.app}, fold draw 0. Blue band: feature lookback of the credited alarm; "
                 f"orange bar: its credited window [s+h+1, s+11]; red band: onset second + confirmation second; "
                 f"filled dot: credited alarm, open: false alarm, grey: alarm during an episode", fontsize=7)
    fig.tight_layout(rect=(0, 0, 1, 0.98))
    fig.savefig(out / f"timelines_{tag}.png", dpi=170)
    meta = Q.provenance(dict(args=vars(a), picks=picks, check=check))
    (out / f"timelines_{tag}_meta.json").write_text(json.dumps(meta, indent=2, default=str))


if __name__ == "__main__":
    main()
