"""Protocol v2 label check (E11): calibration of the received-frame label and its agreement with the decoded label.

Per in-lab call:
  1. Calibration, the same bitrate-versus-bytes method as 15_direction_check.py: on the received label's video
     track (qoe_common.label_track) and 1 Hz grid (t0 = the framesReceived series' startTime), the stats bitrate
     [bytesReceived_in_bits/s] is placed on the grid by real sample time; best lag L in -5..+5 of
     corr(downlink bits in bin k, bitrate at sample k+L) (15's own lagged/best functions). L = +1 means label shift
     +1 s. The same is done for packets ([packetsReceived/s] vs downlink packets).
     Supplementary (label-specific): best lag of corr(downlink packets in bin k, fps at k+L) for the received and
     for the decoded label.
  2. Agreement with the decoded label at label shift S (default +1): onsets (primary event definition) per label;
     decoded onsets matched one-to-one to received onsets within +-1 s (nearest first); onsets only one label has;
     per-second correlation of the two fps series (seconds after the 10 s startup where both exist), pooled per app
     and per call; share of seconds whose missing/present status agrees.
Downlink packets: qoe_common.load_packets(hashed_client=True), exactly as the features.
Outputs (v2/results/): label_v2_calls.csv, label_v2_lags.csv, label_v2_agreement.csv, label_v2_meta.json.
Usage (from v2/): python 26_label_v2_check.py --manifest ../manifest.csv [--shift 1]
"""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

import qoe_common as Q

_spec = importlib.util.spec_from_file_location("dc15", Path(__file__).with_name("15_direction_check.py"))
D15 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(D15)
MAXLAG = 5


def grid_rate(st, track, name, t0, t1):
    s = st.get(f"{track}-{name}")
    if not s or not s.get("startTime"):
        return None, False
    v = Q._vals(s["values"])
    dt = Q.sample_spacing(st, track, len(v), s["startTime"])
    same = pd.Timestamp(s["startTime"]).timestamp() == t0
    return Q.place_rate_on_grid(v, dt, pd.Timestamp(s["startTime"]).timestamp(),
                                pd.Timestamp(s["endTime"]).timestamp()), same


def match_onsets(a, b, tol=1):
    """a, b sorted onset arrays; one-to-one, each a-onset takes the nearest unused b-onset within tol."""
    used, m = np.zeros(len(b), bool), 0
    for t in a:
        d = np.abs(b - t)
        c = np.flatnonzero(~used & (d <= tol))
        if len(c):
            used[c[np.argmin(d[c])]] = True
            m += 1
    return m


def corr(x, y):
    m = ~(np.isnan(x) | np.isnan(y))
    if m.sum() < 10 or np.std(x[m]) == 0 or np.std(y[m]) == 0:
        return np.nan
    return float(np.corrcoef(x[m], y[m])[0, 1])


def one_call(r, S):
    pcs, key, _, _ = Q.label_track(r.label_path)
    st = next(pc["stats"] for pc in pcs.values() if isinstance(pc, dict) and key in pc.get("stats", {}))
    track = key.rsplit("-", 1)[0]
    rec, dec = Q.load_labels(r.label_path, "received_dt"), Q.load_labels(r.label_path, "counter_dt")
    t0, n = float(rec["t"].iloc[0]), len(rec)
    fr = st[f"{track}-framesReceived"]
    t1 = pd.Timestamp(fr["endTime"]).timestamp()
    out = dict(app=r.app, call_id=r.call_id, n_sec=n, grid_same_as_decoded=bool(np.array_equal(rec.t, dec.t)))
    pk, _ = Q.load_packets(r.net_csv, hashed_client=True)
    dn = pk[pk["down"]]
    tt = dn["time"].to_numpy(float)
    bits = D15.per_second(tt, dn["length"].to_numpy(float) * 8, t0, n)
    pkts = D15.per_second(tt, np.ones(len(tt)), t0, n)
    br, same_b = grid_rate(st, track, "[bytesReceived_in_bits/s]", t0, t1)
    pr, same_p = grid_rate(st, track, "[packetsReceived/s]", t0, t1)
    out["bitrate_series_starts_on_label_grid"] = bool(same_b)
    for nm, x, ref in (("bytes", bits, br), ("pkts", pkts, pr)):
        if ref is not None:
            L, rb = D15.best(x, ref[:n] if len(ref) >= n else np.concatenate([ref, np.full(n - len(ref), np.nan)]), MAXLAG)
            out[f"lag_{nm}"], out[f"r_{nm}_best"] = L, rb
    for nm, lab in (("received", rec), ("decoded", dec)):
        L, rb = D15.best(pkts, lab["fps"].to_numpy(float), MAXLAG)
        out[f"lag_fps_{nm}"], out[f"r_fps_{nm}_best"] = L, rb
    fr_, fd_ = Q.shift_labels(rec["fps"].to_numpy(float), S), Q.shift_labels(dec["fps"].to_numpy(float), S)
    on_r, on_d = Q.detect_events(fr_)[0], Q.detect_events(fd_)[0]
    m = match_onsets(np.sort(on_d), np.sort(on_r))
    a, b = fr_.copy(), fd_.copy()
    a[:Q.PRIMARY.startup], b[:Q.PRIMARY.startup] = np.nan, np.nan
    out.update(onsets_received=len(on_r), onsets_decoded=len(on_d), onsets_matched_1s=m,
               corr_per_second=corr(a, b), missing_status_agree=float((np.isnan(fr_) == np.isnan(fd_)).mean()))
    return out, a, b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="../manifest.csv")
    ap.add_argument("--shift", type=int, default=1, help="label shift for the onset comparison")
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    man = Q.read_manifest(a.manifest)
    man = man[man.dataset == "in_lab"].reset_index(drop=True)
    rows, fails, series = [], [], {}
    for i, r in man.iterrows():
        try:
            o, x, y = one_call(r, a.shift)
            rows.append(o)
            series.setdefault(r.app, []).append((x, y))
        except Exception as e:
            fails.append(dict(call_id=r.call_id, error=f"{type(e).__name__}: {e}"[:160]))
        if i % 100 == 0:
            print(f"{i}/{len(man)}", flush=True)
    C = pd.DataFrame(rows)
    C.to_csv(out / "label_v2_calls.csv", index=False)
    lag_rows = []
    for app, g in C.groupby("app"):
        for col, what in (("lag_bytes", "bitrate vs downlink bytes (calibration)"), ("lag_pkts", "packet rate vs downlink packets"),
                          ("lag_fps_received", "received fps vs downlink packets"), ("lag_fps_decoded", "decoded fps vs downlink packets")):
            L = g[col].dropna().astype(int)
            vc = L.value_counts().sort_index()
            lag_rows.append(dict(app=app, series=what, calls=len(L), mode=int(vc.idxmax()), share_at_mode=vc.max() / len(L),
                                 share_at_plus1=float((L == 1).mean()), median=float(L.median()),
                                 distribution=json.dumps({int(k): int(v) for k, v in vc.items()})))
    LG = pd.DataFrame(lag_rows)
    LG.to_csv(out / "label_v2_lags.csv", index=False)
    ag = []
    for app, g in C.groupby("app"):
        x = np.concatenate([s[0] for s in series[app]])
        y = np.concatenate([s[1] for s in series[app]])
        nd, nr, mt = int(g.onsets_decoded.sum()), int(g.onsets_received.sum()), int(g.onsets_matched_1s.sum())
        ag.append(dict(app=app, calls=len(g), onsets_received=nr, onsets_decoded=nd,
                       calls_with_onset_received=int((g.onsets_received > 0).sum()),
                       calls_with_onset_decoded=int((g.onsets_decoded > 0).sum()),
                       matched_within_1s=mt, share_decoded_matched=mt / nd if nd else np.nan,
                       share_received_matched=mt / nr if nr else np.nan, only_decoded=nd - mt, only_received=nr - mt,
                       corr_per_second_pooled=corr(x, y), corr_per_second_call_median=float(g.corr_per_second.median()),
                       calls_with_corr=int(g.corr_per_second.notna().sum()),
                       missing_status_agree_median=float(g.missing_status_agree.median()),
                       grid_same_as_decoded=int(g.grid_same_as_decoded.sum()),
                       bitrate_on_label_grid=int(g.bitrate_series_starts_on_label_grid.sum())))
    AG = pd.DataFrame(ag)
    AG.to_csv(out / "label_v2_agreement.csv", index=False)
    (out / "label_v2_meta.json").write_text(json.dumps(Q.provenance(dict(
        args=vars(a), max_lag=MAXLAG, failures=fails, event_definition=str(Q.PRIMARY))), indent=2, default=str))
    pd.set_option("display.width", 250)
    print(LG.round(3).to_string(index=False))
    print(AG.round(3).T.to_string())
    print("failures:", len(fails), [f["call_id"][-30:] for f in fails])


if __name__ == "__main__":
    main()
