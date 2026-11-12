"""H1 of PROTOCOL_V2.md section 8: is downlink inter-arrival variability (iat_std) higher in the 3 s before an onset
than in control windows of the same call, at least 15 s away from any onset or episode?

No model is trained. Setting IP/UDP, received label, label shift +1, downlink, RTP-eligible calls (the call set of
the main grid). Operationalised as follows (fixed before any H1 number was seen):
  * pre-onset window of onset t = feature rows t-3, t-2, t-1 (row s = packets in [t0+s, t0+s+1); the onset second
    is row t). An onset is used only if all three rows are after the 10 s startup and outside every episode (a
    window inside the recovery of an earlier episode is not a clean "before"); its value = mean iat_std of the rows.
  * control rows of a call = rows after startup, with a label, and at least --gap s away from every episode second
    (episode = onset until fps is back above 0.8 x baseline, as in scoring). Averaging iat_std over all control rows
    equals averaging over all 3 s control windows up to edge effects. A call needs >= --min-control rows.
    The frozen protocol said 15 s and (implicitly) a usable control period; with calls of median 38-56 s and the first
    onset ~20-34 s in, that leaves almost no control rows in calls with an onset. Deviation 2 (PROTOCOL_V2.md):
    primary gap 5 s with >= 5 control rows; gap 10 s is a sensitivity run. With gap >= 5 the control rows never
    overlap the 3 s pre-onset window.
  * per call: d = mean over its usable onsets of (pre-onset value) - (control mean), in ms; also the log ratio
    log(pre / control) (secondary; calls with a zero mean are left out of it).
  * test: mean of d over calls with a 95% call-level bootstrap CI (B = 1000, seed 12345, as everywhere); the share of
    calls with d > 0 is reported beside it. An app with fewer than 20 usable calls is descriptive (no CI).

Usage (from v2/): python 30_h1_timing.py --manifest ../manifest.csv --cache <dir> [--out results/main]
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import cv_helpers as H
import qoe_common as Q

cv = H.cv
PRE = 3            # seconds before the onset
FEATURE = "iat_std"


def call_values(c, shift, GAP):
    fps = Q.shift_labels(c.fps, shift)
    on, en, _, bs = Q.detect_events_ext(fps)
    ep = Q.episode_mask(fps, on, en, bs)
    x = c.X[FEATURE].to_numpy(float) * 1000.0                      # s -> ms
    n = len(x)
    st = Q.PRIMARY.startup
    pre, skipped = [], 0
    for t in on:
        rows = np.arange(t - PRE, t)
        if rows[0] < st or ep[rows].any():
            skipped += 1
            continue
        pre.append(float(x[rows].mean()))
    near = np.zeros(n, bool)                                       # within GAP s of an episode second
    for s in np.flatnonzero(ep):
        near[max(0, s - GAP):min(n, s + GAP + 1)] = True
    ctrl = np.zeros(n, bool)
    ctrl[st:] = True
    ctrl &= ~near & ~np.isnan(fps)
    return dict(call_id=c.call_id, app=c.app, onsets=len(on), used_onsets=len(pre), skipped_onsets=skipped,
                control_rows=int(ctrl.sum()), pre_ms=float(np.mean(pre)) if pre else np.nan,
                control_ms=float(x[ctrl].mean()) if ctrl.any() else np.nan)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", default="results/main")
    ap.add_argument("--label-shift", type=int, default=1)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--apps", nargs="+", default=["meet", "teams", "webex"])
    ap.add_argument("--gap", type=int, default=5, help="control rows at least this many s from any episode (deviation 2)")
    ap.add_argument("--min-control", type=int, default=5, help="control rows needed per call")
    a = ap.parse_args()
    MIN_CONTROL = a.min_control
    sfx = "" if a.gap == 5 else f"_gap{a.gap}"
    Q.set_protocol(label="received", window="corrected", setting="ipudp")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    el = pd.read_csv(Path(__file__).with_name("results") / "rtp" / "rtp_calls.csv")
    ok = set(el.loc[el["eligible"].astype(str) == "True", "call_id"])
    man = Q.read_manifest(a.manifest)
    rows, summ = [], []
    for app in a.apps:
        m = man[(man.app == app) & (man.dataset == "in_lab")].reset_index(drop=True)
        calls, fails = Q.load_all(m, a.cache, variant="down", setting="ipudp")
        calls = [c for c in calls if c.call_id in ok]
        R = pd.DataFrame([call_values(c, a.label_shift, a.gap) for c in calls])
        R["usable"] = (R.used_onsets > 0) & (R.control_rows >= MIN_CONTROL)
        R["d_ms"] = np.where(R.usable, R.pre_ms - R.control_ms, np.nan)
        with np.errstate(all="ignore"):
            R["log_ratio"] = np.where(R.usable & (R.pre_ms > 0) & (R.control_ms > 0),
                                      np.log(R.pre_ms / R.control_ms), np.nan)
        rows.append(R)
        U = R[R.usable].sort_values("call_id")
        desc = Q.is_descriptive(len(U))
        W = cv.boot_weights(list(U.call_id), a.boot)
        row = dict(app=app, calls=len(R), calls_with_onset=int((R.onsets > 0).sum()), usable_calls=len(U),
                   onsets=int(R.onsets.sum()), used_onsets=int(U.used_onsets.sum()),
                   skipped_onsets=int(R.skipped_onsets.sum()), descriptive=desc,
                   pre_ms_mean=U.pre_ms.mean(), control_ms_mean=U.control_ms.mean())
        for k in ("d_ms", "log_ratio"):
            v = U[k].to_numpy(float)
            fin = np.isfinite(v)
            with np.errstate(all="ignore"):
                b = (W[:, fin] @ v[fin]) / W[:, fin].sum(1)
            lo, hi = (np.nan, np.nan) if desc else cv.ci(b)
            row.update({k: float(np.mean(v[fin])) if fin.any() else np.nan, f"{k}_lo": lo, f"{k}_hi": hi,
                        f"{k}_median": float(np.median(v[fin])) if fin.any() else np.nan,
                        f"{k}_share_positive": float(np.mean(v[fin] > 0)) if fin.any() else np.nan,
                        f"{k}_n": int(fin.sum())})
        summ.append(row)
        print(f"{app}: {len(U)} usable calls, {row['used_onsets']} onsets used ({row['skipped_onsets']} skipped); "
              f"pre {row['pre_ms_mean']:.2f} ms vs control {row['control_ms_mean']:.2f} ms; "
              f"d = {row['d_ms']:+.2f} ms [{row['d_ms_lo']:+.2f}, {row['d_ms_hi']:+.2f}], "
              f"{row['d_ms_share_positive']:.0%} of calls positive" + (" (descriptive)" if desc else ""), flush=True)
    pd.concat(rows).to_csv(out / f"h1_timing{sfx}_calls.csv", index=False)
    pd.DataFrame(summ).to_csv(out / f"h1_timing{sfx}.csv", index=False)
    meta = Q.provenance(dict(args=vars(a), feature=FEATURE, pre_window_s=PRE, control_gap_s=a.gap,
                             min_control_rows=MIN_CONTROL, bootstrap_seed=cv.BOOT_SEED,
                             hypothesis="H1, PROTOCOL_V2.md section 8"))
    (out / f"h1_timing{sfx}_meta.json").write_text(json.dumps(meta, indent=2, default=str))


if __name__ == "__main__":
    main()
