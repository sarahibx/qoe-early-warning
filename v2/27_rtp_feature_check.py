"""RTP setting: eligibility counts and feature sanity checks. NO model is trained or evaluated here (ground rule).

For every in-lab call the --setting rtp features are built (qoe_common.load_all(setting="rtp"), received label,
downlink variant; cache <cache>_down_recv_rtp). Then:
  1. Eligibility per app (rtp_features.eligibility): all calls, calls built, eligible calls, onsets under the
     received label (label shift +1, primary event definition, as 05_cv_eval) and calls with >= 1 onset, for all
     built calls and for the eligible ones; every excluded call with its reason.
  2. Checks of the build: IP/UDP columns identical to the ipudp cache (<cache>_down_recv) for every call; valid SSRC
     count and video payload type against the task-2 audit (../results/audit/rtp_coverage_downlink.csv).
  3. Per app, over eligible calls and monitored seconds (>= 10 s): the distribution (quantiles) and missing rate of
     every RTP base feature.
  4. Bug check: correlation of rtp_frames with the received frame-rate label (label shift 0 / +1 / +2; +1 is the
     calibrated alignment), pooled per app and median per call.
  5. Plots: per-feature distributions (ECDF per app); one call per app (the first eligible call by call_id with
     at least one onset): frames completed, the received label and the downlink packet rate, onsets marked.
  6. Sequence discontinuities: video SSRCs whose 16-bit sequence jumps by more than 3000 (RFC 3550 MAX_DROPOUT)
     and the losses they produce under the 200 ms rule (reported, the definition is not changed).
Outputs (results/rtp/): rtp_eligibility.csv, rtp_excluded_calls.csv, rtp_feature_distribution.csv,
rtp_frames_label_corr.csv, rtp_seq_jumps.csv, rtp_checks.json, rtp_feature_ecdf.png, rtp_example_calls.png.
Usage (from v2/): python 27_rtp_feature_check.py --manifest ../manifest.csv --cache <dir>
"""
import argparse
import json
import pickle
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import qoe_common as Q
import rtp_features as RF

APPS = ("meet", "teams", "webex")
SHIFT = 1
# reference chart palette (dataviz skill, light; validated): surface, ink, categorical slots 1-3 in fixed order
SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e6e5e1"
COL = {"meet": "#2a78d6", "teams": "#eb6834", "webex": "#1baf7a"}
MAX_DROPOUT = 3000


def onsets_of(fps):
    return Q.detect_events_ext(Q.shift_labels(fps, SHIFT))[0]


def corr(x, y):
    m = ~(np.isnan(x) | np.isnan(y))
    if m.sum() < 20 or np.std(x[m]) == 0 or np.std(y[m]) == 0:
        return np.nan
    return float(np.corrcoef(x[m], y[m])[0, 1])


def style(ax):
    ax.set_facecolor(SURFACE)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color(INK2)
    ax.tick_params(colors=INK2, labelsize=7)
    ax.grid(color=GRID, lw=0.6)
    ax.set_axisbelow(True)


def seq_jumps(row, call):
    """Video SSRCs with a sequence step > MAX_DROPOUT (arrival order); losses in the seconds of those steps."""
    pk, _ = Q.load_packets(row.net_csv, hashed_client=True)
    t0 = float(Q.load_labels(row.label_path, "received_dt")["t"].iloc[0])
    dn = RF.downlink_rtp(pk)
    out = []
    for ss in call.meta["rtp_video_ssrc_ids"]:
        g = dn[(dn.ssrc == ss) & (dn.pt == call.meta["rtp_video_pt"])].dropna(subset=["seq"])
        sq = RF.unwrap(g.seq.to_numpy(np.int64), 16)
        d = np.diff(sq)
        for i in np.flatnonzero(np.abs(d) > MAX_DROPOUT):
            out.append(dict(app=row.app, call_id=row.call_id, ssrc=ss, step=int(d[i]),
                            row_s=int(np.floor(g.time.iloc[i + 1] - t0))))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="../manifest.csv")
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", default="results/rtp")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    Q.set_protocol(label="received", setting="rtp")          # features only; no model
    man = Q.read_manifest(a.manifest)
    man = man[man.dataset == "in_lab"].reset_index(drop=True)
    by_id = {r.call_id: r for r in man.itertuples()}

    calls, fails = Q.load_all(man, a.cache, variant="down", setting="rtp")
    ip_dir = Q.cache_dir_for(a.cache, "down", "received_dt", "ipudp")
    print(f"built {len(calls)} calls, {len(fails)} failures", flush=True)

    # ---- 2. checks of the build
    # the ipudp cache was built before the stable-sort fix of load_packets (2026-10-20): exact equality, and the
    # size of any difference (summation order can move float sums in the last bits)
    same, diff_ip, missing_ip, diff_cols, max_abs, fps_diff = 0, [], 0, set(), 0.0, 0
    for c in calls:
        f = ip_dir / f"in_lab__{c.call_id}__rtp0.pkl"
        if not f.exists():
            missing_ip += 1
            continue
        ci = pickle.loads(f.read_bytes())
        Xr = c.X[ci.X.columns]
        ok = ci.X.equals(Xr) and np.array_equal(ci.fps, c.fps, equal_nan=True)
        same += ok
        if not ok:
            diff_ip.append(c.call_id)
            d = np.abs(Xr.to_numpy(float) - ci.X.to_numpy(float))
            diff_cols |= set(ci.X.columns[(d > 0).any(0)])
            max_abs = max(max_abs, float(np.nanmax(d)))
            fps_diff += not np.array_equal(ci.fps, c.fps, equal_nan=True)
    aud_p = Path("../results/audit/rtp_coverage_downlink.csv")
    aud_check = {}
    if aud_p.exists():
        A = pd.read_csv(aud_p).set_index("call_id")
        k = [c for c in calls if c.call_id in A.index]
        aud_check = dict(compared=len(k),
                         valid_ssrcs_equal=int(sum(A.loc[c.call_id, "ssrcs_valid"] == c.meta["rtp_valid_ssrcs"] for c in k)),
                         video_pt_equal=int(sum(pd.isna(A.loc[c.call_id, "largest_mean_size_pt"]) and c.meta["rtp_video_pt"] is None
                                                or A.loc[c.call_id, "largest_mean_size_pt"] == c.meta["rtp_video_pt"] for c in k)))

    # ---- 1. eligibility
    rows, excl = [], []
    for f_id, err in fails:
        r = by_id[f_id]
        excl.append(dict(app=r.app, call_id=f_id, reason=f"failed to build (also fails in the IP/UDP setting): {err}"[:200]))
    info = []
    for c in calls:
        on = onsets_of(c.fps)
        info.append(dict(app=c.app, call_id=c.call_id, eligible=c.meta["rtp_eligible"], onsets=len(on),
                         byte_share=c.meta["rtp_byte_share_after_startup"], video_pt=c.meta["rtp_video_pt"],
                         valid_ssrcs=c.meta["rtp_valid_ssrcs"], video_ssrcs=c.meta["rtp_video_ssrcs"]))
        if not c.meta["rtp_eligible"]:
            excl.append(dict(app=c.app, call_id=c.call_id, reason=c.meta["rtp_exclusion"], onsets=len(on),
                             byte_share_after_startup=c.meta["rtp_byte_share_after_startup"]))
    I = pd.DataFrame(info)
    for app in APPS:
        g = I[I.app == app]
        e = g[g.eligible]
        rows.append(dict(app=app, calls_manifest=int((man.app == app).sum()), calls_built=len(g), eligible=len(e),
                         excluded=int((man.app == app).sum()) - len(e),
                         onsets_all_built=int(g.onsets.sum()), calls_with_onset_all_built=int((g.onsets > 0).sum()),
                         onsets_eligible=int(e.onsets.sum()), calls_with_onset_eligible=int((e.onsets > 0).sum()),
                         byte_share_median=float(g.byte_share.median()), byte_share_min=float(g.byte_share.min()),
                         video_pt=" ".join(f"{int(k)}:{v}" for k, v in e.video_pt.value_counts().items()),
                         video_ssrcs=" ".join(f"{int(k)}:{v}" for k, v in e.video_ssrcs.value_counts().sort_index().items())))
    E = pd.DataFrame(rows)
    E.to_csv(out / "rtp_eligibility.csv", index=False)
    pd.DataFrame(excl).to_csv(out / "rtp_excluded_calls.csv", index=False)
    I.to_csv(out / "rtp_calls.csv", index=False)

    # ---- 3. distributions and missing rates (eligible calls, monitored seconds)
    elig = [c for c in calls if c.meta["rtp_eligible"]]
    raw = {app: pd.concat([c.meta["rtp_raw"].iloc[Q.PRIMARY.startup:] for c in elig if c.app == app]) for app in APPS}
    drows = []
    for app in APPS:
        R = raw[app]
        for f in RF.RTP_BASE:
            x = R[f].to_numpy(float)
            v = x[~np.isnan(x)]
            q = np.percentile(v, [1, 10, 50, 90, 99]) if len(v) else [np.nan] * 5
            drows.append(dict(app=app, feature=f, seconds=len(x), missing_rate=float(np.isnan(x).mean()),
                              mean=float(v.mean()) if len(v) else np.nan, p1=q[0], p10=q[1], p50=q[2], p90=q[3], p99=q[4],
                              max=float(v.max()) if len(v) else np.nan, share_zero=float((v == 0).mean()) if len(v) else np.nan))
    D = pd.DataFrame(drows)
    D.to_csv(out / "rtp_feature_distribution.csv", index=False)

    # ---- causal stream selection vs the whole-call choice (rows after startup, eligible calls)
    arows = []
    for app in APPS:
        cs = [c for c in elig if c.app == app]
        n_r = sum(c.meta["rtp_sel_rows"] for c in cs)
        sv = sum(c.meta["rtp_sel_same_video"] for c in cs)
        sa = sum(c.meta["rtp_sel_same_all"] for c in cs)
        nv = sum(c.meta["rtp_sel_no_video"] for c in cs)
        arows.append(dict(app=app, calls=len(cs), rows_after_startup=n_r, same_video_stream=sv,
                          share_same_video_stream=sv / n_r if n_r else np.nan, same_video_and_valid_set=sa,
                          share_same_video_and_valid_set=sa / n_r if n_r else np.nan, rows_without_video=nv,
                          calls_all_rows_same_video=int(sum(c.meta["rtp_sel_same_video"] == c.meta["rtp_sel_rows"] for c in cs))))
    A = pd.DataFrame(arows)
    A.to_csv(out / "rtp_selection_agreement.csv", index=False)

    # ---- 4. frames completed vs the received label
    crows = []
    for app in APPS:
        cs = [c for c in elig if c.app == app]
        for S in (0, 1, 2):
            xs, ys, per = [], [], []
            for c in cs:
                fr = c.meta["rtp_raw"]["rtp_frames"].to_numpy(float).copy()
                fp = Q.shift_labels(c.fps, S).astype(float).copy()
                fr[:Q.PRIMARY.startup] = np.nan
                xs.append(fr)
                ys.append(fp)
                per.append(corr(fr, fp))
            x, y = np.concatenate(xs), np.concatenate(ys)
            per = np.array(per, float)
            m = ~(np.isnan(x) | np.isnan(y))
            crows.append(dict(app=app, label_shift=S, calls=len(cs), seconds=int(m.sum()), corr_pooled=corr(x, y),
                              corr_call_median=float(np.nanmedian(per)), corr_call_p10=float(np.nanpercentile(per, 10)),
                              calls_with_corr=int(np.isfinite(per).sum()),
                              calls_corr_below_0_5=int(np.sum(per < 0.5)),
                              frames_per_label_frame=float(np.nansum(x[m]) / np.nansum(y[m]))))
    C = pd.DataFrame(crows)
    C.to_csv(out / "rtp_frames_label_corr.csv", index=False)

    # ---- 6. sequence discontinuities
    jrows = []
    for c in elig:
        jrows += seq_jumps(by_id[c.call_id], c)
    J = pd.DataFrame(jrows, columns=["app", "call_id", "ssrc", "step", "row_s"])
    J.to_csv(out / "rtp_seq_jumps.csv", index=False)
    lost_tot = {app: float(raw[app]["rtp_lost"].sum()) for app in APPS}
    big = {app: float(raw[app]["rtp_lost"][raw[app]["rtp_lost"] > MAX_DROPOUT / 3].sum()) for app in APPS}

    # ---- 5. plots
    fig, axes = plt.subplots(3, 4, figsize=(13, 8.2), facecolor=SURFACE)
    for ax, f in zip(axes.ravel(), RF.RTP_BASE):
        style(ax)
        for app in APPS:
            v = raw[app][f].dropna().to_numpy(float)
            if not len(v):
                continue
            lo_, hi_ = np.percentile(v, [0.5, 99.5])
            v = np.sort(np.clip(v, lo_, hi_))
            ax.plot(v, np.arange(1, len(v) + 1) / len(v), color=COL[app], lw=2, label=app)
        miss = " / ".join(f"{D[(D.app == a_) & (D.feature == f)].missing_rate.iloc[0]:.0%}" for a_ in APPS)
        ax.set_title(f"{f}\nmissing (meet / teams / webex): {miss}", fontsize=7.5, color=INK)
        ax.set_ylim(0, 1)
    axes[0, 0].set_ylabel("share of seconds", fontsize=7.5, color=INK2)
    axes[0, 0].legend(fontsize=7, frameon=False)
    fig.suptitle("RTP features per second, eligible calls, monitored seconds (>= 10 s): ECDF per app "
                 "(x clipped to the 0.5-99.5 percentile range; table: rtp_feature_distribution.csv)", fontsize=9, color=INK)
    fig.tight_layout()
    fig.savefig(out / "rtp_feature_ecdf.png", dpi=160, facecolor=SURFACE)

    fig, axes = plt.subplots(3, 3, figsize=(13, 7.4), sharex="col", facecolor=SURFACE)
    picks = {}
    for j, app in enumerate(APPS):
        cs = sorted([c for c in elig if c.app == app and len(onsets_of(c.fps))], key=lambda c: c.call_id)
        if not cs:
            continue
        c = cs[0]
        picks[app] = c.call_id
        on = onsets_of(c.fps)
        t = np.arange(len(c.fps))
        R = c.meta["rtp_raw"]
        series = ((R["rtp_frames"].to_numpy(float), "frames completed per s (RTP)"),
                  (Q.shift_labels(c.fps, SHIFT), "received frame-rate label (fps, shift +1)"),
                  (c.X["pkts"].to_numpy(float), "downlink packets per s (IP/UDP)"))
        for i, (y, what) in enumerate(series):
            ax = axes[i, j]
            style(ax)
            ax.step(t, y, where="post", color=COL[app], lw=1.6)
            for o in on:
                ax.axvline(o, color=INK2, lw=1, ls="--")
            ax.set_ylabel(what, fontsize=7, color=INK2)
            if i == 0:
                ax.set_title(f"{app}: {c.call_id[-40:]}\nr(frames, label) = {corr(R['rtp_frames'].to_numpy(float), Q.shift_labels(c.fps, SHIFT)):.2f}; "
                             f"dashed = onsets", fontsize=7.5, color=INK)
            if i == 2:
                ax.set_xlabel("second of the label grid (row s)", fontsize=7, color=INK2)
    fig.suptitle("One call per app (first eligible call by id with an onset): frames completed vs the received label "
                 "and the downlink packet rate", fontsize=9, color=INK)
    fig.tight_layout()
    fig.savefig(out / "rtp_example_calls.png", dpi=160, facecolor=SURFACE)

    checks = dict(ipudp_columns_identical_to_ipudp_cache=same, ipudp_differs_n=len(diff_ip),
                  ipudp_differs_columns=sorted(diff_cols), ipudp_differs_max_abs=max_abs, ipudp_differs_labels=fps_diff,
                  ipudp_differs=diff_ip, ipudp_cache_missing=missing_ip,
                  task2_audit_check=aud_check, build_failures=[f for f, _ in fails], example_calls=picks,
                  seq_jumps_gt_max_dropout=dict(calls=int(J.call_id.nunique()) if len(J) else 0, steps=len(J),
                                                by_app=J.groupby("app").call_id.nunique().to_dict() if len(J) else {}),
                  lost_total=lost_tot, lost_in_seconds_with_more_than_1000=big,
                  restarts_total={app: float(raw[app]["rtp_restarts"].sum()) for app in APPS},
                  calls_with_restart={app: int(sum(c.meta["rtp_raw"]["rtp_restarts"].sum() > 0 for c in elig if c.app == app))
                                      for app in APPS},
                  no_video_rows={app: int(sum(c.meta["rtp_raw"]["rtp_no_video"].sum() for c in elig if c.app == app))
                                 for app in APPS},
                  no_video_rows_after_startup={app: int(sum(c.meta["rtp_raw"]["rtp_no_video"].iloc[RF.STARTUP_S:].sum()
                                                            for c in elig if c.app == app)) for app in APPS})
    (out / "rtp_checks.json").write_text(json.dumps(Q.provenance(dict(
        args=vars(a), shift=SHIFT, rules=dict(min_pkts=RF.MIN_PKTS, min_step1=RF.MIN_STEP1,
                                              eligible_byte_share=RF.ELIGIBLE_BYTE_SHARE, overdue_s=RF.LOSS_OVERDUE_S,
                                              max_dropout=RF.MAX_DROPOUT, max_misorder=RF.MAX_MISORDER,
                                              jump_min_step=RF.JUMP_MIN_STEP, jump_rate_factor=RF.JUMP_RATE_FACTOR,
                                              jump_rate_window_s=RF.JUMP_RATE_WINDOW_S),
        **checks)), indent=2, default=str))
    pd.set_option("display.width", 250)
    print(E.to_string(index=False))
    print(A.round(4).to_string(index=False))
    print(C.round(3).to_string(index=False))
    print(D.round(3).to_string(index=False))
    print(json.dumps(checks, indent=1, default=str)[:3000])


if __name__ == "__main__":
    main()
