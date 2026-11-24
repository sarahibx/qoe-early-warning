"""Five-draw summary of the main grid in both settings, and the paired differences of PROTOCOL_V2.md section 8.

Reads cv_in_lab_<app>_shift<S>_<rtpcalls|rtp>_draw<r>_parts.pkl, written by
  05_cv_eval.py --draw r --call-set rtp_eligible --setting ipudp|rtp
For every (app, setting, rule, method, h) and metric: the mean over draws (primary), the min-max range over draws and
a 95% CI for that mean. The CI uses the method of 21_multi_draw.py: a call-level bootstrap (seed 12345) with the
same resampled calls in every draw AND both settings (calls sorted by id), the statistic computed per draw on each
resample and averaged over draws. Paired differences use the same resamples:
  H3     RTP - IP/UDP, for each observer model, same rule and horizon (same calls and folds)
  H2     model - traffic_change, within a setting
  random model - random (budget rules; random scores with the threshold chosen on validation) and
         model - vr_model (valF1 rule; the primary random control)
  ref    model - telemetry_rf (privileged, 1 s delay) and model - telemetry_rf_d0 (deviation 1, no delay)
Metrics use the formulas of 05_cv_eval.boot / qoe_common.aggregate; share_ge3 / share_ge5 = onsets warned with
delivered warning >= 3 / 5 s, over all onsets. A cell with fewer than 20 calls containing an onset is descriptive:
point estimates only (no CI, no difference rows).

Usage (from v2/): python 29_combine_settings.py --dir results/main --apps meet teams webex --draws 5
Outputs in --dir: settings_summary.csv, settings_pairwise.csv, settings_meta.json
"""
import argparse
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

import cv_helpers as H
import qoe_common as Q

cv = H.cv
SETTINGS = {"ipudp": "rtpcalls", "rtp": "rtp"}
OBSERVER = ("logreg", "random_forest", "hgb")
METRICS = ("share_ge3", "share_ge5", "recall", "precision", "f1", "fa_per_hour", "fa_per_hour_strict")


def metric_arrays(pl, W):
    """Metric arrays (one value per row of W) for the per-call parts `pl`, aligned with the columns of W."""
    def g(f):
        return np.array([f(p) for p in pl], float)
    ev, tp, fp = g(lambda p: p["events"]), g(lambda p: p["warned"]), g(Q.false_alarms)
    fs = g(lambda p: p["alarms"] - p["hit_alarms"])
    hr, ha = g(lambda p: p["hours"]), g(lambda p: p.get("hours_all", p["hours"]))
    d3, d5 = g(lambda p: p["warned_dw3"]), g(lambda p: p["warned_dw5"])
    EV, TP, FP, FS, HR, HA, D3, D5 = (W @ x for x in (ev, tp, fp, fs, hr, ha, d3, d5))
    with np.errstate(all="ignore"):
        den = 2 * TP + FP + (EV - TP)
        return dict(share_ge3=np.where(EV > 0, D3 / EV, np.nan), share_ge5=np.where(EV > 0, D5 / EV, np.nan),
                    recall=np.where(EV > 0, TP / EV, np.nan),
                    precision=np.where(TP + FP > 0, TP / (TP + FP), np.nan),
                    f1=np.where(den > 0, 2 * TP / den, np.nan), fa_per_hour=FP / HR, fa_per_hour_strict=FS / HA)


def load(d, app, setting, r, shift):
    sh = f"_shift{shift}" if shift else ""                       # 05_cv_eval.py omits the shift from the tag at 0
    f = Path(d) / f"cv_in_lab_{app}{sh}_{SETTINGS[setting]}_draw{r}_parts.pkl"
    with open(f, "rb") as fh:
        res = pickle.load(fh)
    assert res["draw"] == r and res["setting"] == setting and res["call_set"] == "rtp_eligible", f
    assert res["label_shift"] == shift, f
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--apps", nargs="+", default=["meet", "teams", "webex"])
    ap.add_argument("--draws", type=int, default=5)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--label-shift", type=int, default=1)
    ap.add_argument("--settings", nargs="+", default=list(SETTINGS), choices=list(SETTINGS))
    a = ap.parse_args()
    out = Path(a.dir)
    summ, pair, info = [], [], {}
    for app in a.apps:
        # arrays[(setting, rule, method, h)][metric] = (points over draws, bootstrap array averaged over draws)
        arrays, ids, protocols = {}, None, set()
        for s in a.settings:
            per = {}
            for r in range(a.draws):
                res = load(a.dir, app, s, r, a.label_shift)
                protocols.add(json.dumps({k: v for k, v in res["protocol"].items() if k != "setting"}, sort_keys=True))
                srt = sorted(res["order"])
                if ids is None:
                    ids = srt
                assert srt == ids, f"{app} {s} draw {r}: call set differs from the first run"
                pos = {c: i for i, c in enumerate(res["order"])}
                W = cv.boot_weights(srt, a.boot)                          # every call its own group, as in 05
                one = np.ones((1, len(srt)))
                for rule, d in res["parts"].items():
                    for (m, h), pl in d.items():
                        pl = [pl[pos[c]] for c in srt]
                        pt, bs = metric_arrays(pl, one), metric_arrays(pl, W)
                        slot = per.setdefault((rule, m, h), {k: ([], []) for k in METRICS})
                        for k in METRICS:
                            slot[k][0].append(float(pt[k][0]))
                            slot[k][1].append(bs[k])
                        if r == 0 and (rule, m, h) == ("valF1", "majority", 1):
                            info[(app, s)] = dict(events=int(sum(p["events"] for p in pl)),
                                                  calls_with_onset=int(sum(p["events"] > 0 for p in pl)),
                                                  calls=len(pl))
            for key, slot in per.items():
                arrays[(s,) + key] = {k: (np.array(v[0]), np.nanmean(np.stack(v[1]), axis=0)) for k, v in slot.items()}
        assert len(protocols) == 1, f"{app}: runs differ in protocol settings: {protocols}"
        descriptive = Q.is_descriptive(info[(app, a.settings[0])]["calls_with_onset"])

        for (s, rule, m, h), mets in sorted(arrays.items()):
            row = dict(app=app, setting=s, rule=rule, method=m, h=h, descriptive=descriptive,
                       **info[(app, s)], draws=a.draws)
            for k, (pts, arr) in mets.items():
                lo, hi = (np.nan, np.nan) if descriptive else cv.ci(arr)
                row.update({k: np.nanmean(pts), f"{k}_min": np.nanmin(pts), f"{k}_max": np.nanmax(pts),
                            f"{k}_lo": lo, f"{k}_hi": hi,
                            f"{k}_per_draw": json.dumps([None if np.isnan(p) else round(float(p), 4) for p in pts])})
            summ.append(row)
        if descriptive:
            continue

        def diff(ka, kb, kind):
            if ka not in arrays or kb not in arrays:
                return
            row = dict(app=app, kind=kind, setting_a=ka[0], method_a=ka[2], setting_b=kb[0], method_b=kb[2],
                       rule=ka[1], h=ka[3])
            for k in METRICS:
                pa, arr_a = arrays[ka][k]
                pb, arr_b = arrays[kb][k]
                d = pa - pb
                lo, hi = cv.ci(arr_a - arr_b)
                row.update({k: np.nanmean(d), f"{k}_min": np.nanmin(d), f"{k}_max": np.nanmax(d),
                            f"{k}_lo": lo, f"{k}_hi": hi})
            pair.append(row)

        rules = sorted({k[1] for k in arrays})
        hs = sorted({k[3] for k in arrays})
        for rule in rules:
            for h in hs:
                for m in OBSERVER:
                    if set(a.settings) == set(SETTINGS):
                        diff(("rtp", rule, m, h), ("ipudp", rule, m, h), "H3_rtp_minus_ipudp")
                    for s in a.settings:
                        diff((s, rule, m, h), (s, rule, "traffic_change", h), "H2_model_minus_traffic")
                        ctrl = f"vr_{m}" if rule == "valF1" else "random"
                        diff((s, rule, m, h), (s, rule, ctrl, h), f"model_minus_{'vr' if rule == 'valF1' else 'random'}")
                        for t in ("telemetry_rf", "telemetry_rf_d0"):
                            diff((s, rule, m, h), (s, rule, t, h), f"model_minus_{t}")

    S = pd.DataFrame(summ)
    S.to_csv(out / "settings_summary.csv", index=False)
    pd.DataFrame(pair).to_csv(out / "settings_pairwise.csv", index=False)
    meta = Q.provenance(dict(args=vars(a), cells={f"{k[0]}/{k[1]}": v for k, v in info.items()},
                             bootstrap="call-level, seed %d, same resampled calls in every draw and setting" % cv.BOOT_SEED,
                             primary_endpoint="share_ge3, random_forest, h = 1, rule fa10 (PROTOCOL_V2.md section 7)"))
    (out / "settings_meta.json").write_text(json.dumps(meta, indent=2, default=str))

    prim = S[(S.rule == "fa10") & (S.h == 1) & (S.method.isin(["random_forest", "telemetry_rf", "telemetry_rf_d0",
                                                                 "traffic_change", "random"]))]
    pd.set_option("display.width", 220)
    print(prim[["app", "setting", "method", "events", "share_ge3", "share_ge3_min", "share_ge3_max", "share_ge3_lo",
                "share_ge3_hi", "recall", "fa_per_hour"]].round(3).to_string(index=False))
    if pair:
        P = pd.DataFrame(pair)
        P = P[(P.rule == "fa10") & (P.h == 1) & (P.method_a == "random_forest")]
        print(P[["app", "kind", "setting_a", "method_b", "share_ge3", "share_ge3_lo", "share_ge3_hi", "recall",
                 "recall_lo", "recall_hi"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
