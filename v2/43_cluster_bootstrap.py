"""T1 of docs/FINAL_EXPERIMENTS_PROTOCOL.md: every reported interval under call-level and cluster bootstraps.

Quantities (progress report 3): Table 1 (share of onsets warned >= 3 s at fa10, h = 1; random forest IP/UDP and
IP/UDP + RTP, telemetry_rf, traffic_change, random), Table 2 (model - random, H2 model - traffic rule in both settings,
H3 RTP - IP/UDP, model - telemetry_rf), H1 (pre-onset minus control iat_std, ms) and the Meet <-> Teams transfer
(in-app, transfer, transfer - in-app).

Bootstraps (percentile 95% intervals; paired: one weight matrix per application is applied to every method, setting
and fold draw, and the five-draw mean is taken per resample, as in 29_combine_settings.py):
  call        resample calls, B = 1000 (as reported; reproduces the reported intervals -- checked)
  profile     resample impairment profiles, B = 2000 (each profile is one call within an application, so this is the
              call-level bootstrap with 2000 resamples)
  throughput  resample 30 equal-count blocks of calls ordered by the profile's throughput parameter f1, B = 2000
  recording   resample 30 consecutive blocks of calls ordered by recording time, B = 2000
Clusters are defined on all evaluated calls of an application (RTP-eligible set), independent of outcomes.

Usage (from v2/): python 43_cluster_bootstrap.py
Outputs: results/final/t1_cluster_bootstrap.csv (one row per quantity, the four intervals side by side),
results/final/t1_cluster_bootstrap_meta.json
"""
import importlib.util
import json
import pickle
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd

import cv_helpers as H
import qoe_common as Q

cv = H.cv
_spec = importlib.util.spec_from_file_location("c29", Path(__file__).with_name("29_combine_settings.py"))
c29 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(c29)

MAIN = Path("results/main")
OUT = Path("results/final")
APPS = ("meet", "teams")
SCHEMES = {"call": 1000, "profile": 2000, "throughput": 2000, "recording": 2000}
N_BLOCKS = 30


def fields(cid):
    m = re.search(r"-(\d+)_(\d+)_(\d+)_(\d+)_(\d+)_(\d+)_(\d+)-(\d+)$", cid)
    assert m, cid
    return [int(x) for x in m.groups()]


def cluster_ids(ids):
    """Cluster label per call (ids sorted) for each scheme."""
    f = np.array([fields(c) for c in ids])
    prof = ["_".join(map(str, r[:7])) for r in f]
    out = {"call": list(ids), "profile": prof}
    for name, order in (("throughput", np.lexsort((np.array(prof), f[:, 0]))), ("recording", np.argsort(f[:, 7]))):
        lab = np.empty(len(ids), int)
        for b, blk in enumerate(np.array_split(order, N_BLOCKS)):
            lab[blk] = b
        out[name] = [f"{name}{x}" for x in lab]
    assert len(set(prof)) == len(ids), "a profile holds more than one call"
    return out


def weights(groups, B):
    """cv.boot_weights with a chosen B (same seed and construction)."""
    groups = list(groups)
    uniq = list(dict.fromkeys(groups))
    gi = np.array([uniq.index(g) for g in groups])
    R = np.random.default_rng(cv.BOOT_SEED).integers(0, len(uniq), (B, len(uniq)))
    counts = np.stack([np.bincount(row, minlength=len(uniq)) for row in R])
    return counts[:, gi].astype(float)


def main_grid(app, Ws):
    """share_ge3 (point, per-scheme bootstrap arrays) for the Table 1 / 2 cells, five-draw means."""
    cells = {("ipudp", "random_forest"), ("rtp", "random_forest"), ("ipudp", "telemetry_rf"),
             ("ipudp", "traffic_change"), ("rtp", "traffic_change"), ("ipudp", "random"), ("rtp", "random")}
    acc = {c: dict(pt=[], bs={s: [] for s in Ws}) for c in cells}
    ids = None
    for s in ("ipudp", "rtp"):
        for r in range(5):
            res = c29.load(MAIN, app, s, r, 1)
            srt = sorted(res["order"])
            ids = ids or srt
            assert srt == ids
            pos = {c: i for i, c in enumerate(res["order"])}
            for (cs, m) in cells:
                if cs != s:
                    continue
                pl = [res["parts"]["fa10"][(m, 1)][pos[c]] for c in srt]
                acc[(cs, m)]["pt"].append(float(c29.metric_arrays(pl, np.ones((1, len(srt))))["share_ge3"][0]))
                for sch, W in Ws.items():
                    acc[(cs, m)]["bs"][sch].append(c29.metric_arrays(pl, W)["share_ge3"])
    return {c: (np.mean(v["pt"]), {s: np.nanmean(np.stack(x), axis=0) for s, x in v["bs"].items()})
            for c, v in acc.items()}


def main():
    t0 = time.time()
    rows = []
    rep = pd.read_csv(MAIN / "settings_summary.csv")
    repp = pd.read_csv(MAIN / "settings_pairwise.csv")
    h1 = pd.read_csv(MAIN / "h1_timing_calls.csv")
    tr = [pickle.load(open(Path("results/transfer") / f"transfer_draw{r}.pkl", "rb"))["stats"] for r in range(5)]
    meta_cl = {}

    def add(app, block, quantity, pt, arrs, reported=None):
        row = dict(app=app, block=block, quantity=quantity, estimate=pt)
        for s, arr in arrs.items():
            row[f"{s}_lo"], row[f"{s}_hi"] = cv.ci(arr)
        if reported is not None:
            row["reported_lo"], row["reported_hi"] = reported
        rows.append(row)

    for app in APPS:
        ids = sorted(c29.load(MAIN, app, "ipudp", 0, 1)["order"])
        cl = cluster_ids(ids)
        meta_cl[app] = {s: dict(clusters=len(set(g)), calls=len(g)) for s, g in cl.items()}
        Ws = {s: weights(cl[s], B) for s, B in SCHEMES.items()}
        G = main_grid(app, Ws)
        names = {("ipudp", "random_forest"): "network model, IP/UDP", ("rtp", "random_forest"): "network model, RTP",
                 ("ipudp", "telemetry_rf"): "receiver frame-rate history", ("ipudp", "traffic_change"):
                 "traffic-change rule", ("ipudp", "random"): "random alarms"}
        for key, nm in names.items():
            r = rep[(rep.app == app) & (rep.setting == key[0]) & (rep.method == key[1]) & (rep.rule == "fa10")
                    & (rep.h == 1)].iloc[0]
            assert abs(r.share_ge3 - G[key][0]) < 1e-12
            add(app, "Table 1", nm, G[key][0], G[key][1], (r.share_ge3_lo, r.share_ge3_hi))
        diffs = [("model - random alarms", ("ipudp", "random_forest"), ("ipudp", "random"), "model_minus_random"),
                 ("H2: model - traffic rule (IP/UDP)", ("ipudp", "random_forest"), ("ipudp", "traffic_change"),
                  "H2_model_minus_traffic"),
                 ("H2: model - traffic rule (RTP)", ("rtp", "random_forest"), ("rtp", "traffic_change"),
                  "H2_model_minus_traffic"),
                 ("H3: RTP - IP/UDP", ("rtp", "random_forest"), ("ipudp", "random_forest"), "H3_rtp_minus_ipudp"),
                 ("model - frame-rate history", ("ipudp", "random_forest"), ("ipudp", "telemetry_rf"),
                  "model_minus_telemetry_rf")]
        for nm, ka, kb, kind in diffs:
            q = repp[(repp.app == app) & (repp.kind == kind) & (repp.setting_a == ka[0]) & (repp.method_a == ka[1])
                     & (repp.method_b == kb[1]) & (repp.rule == "fa10") & (repp.h == 1)].iloc[0]
            pt = G[ka][0] - G[kb][0]
            assert abs(q.share_ge3 - pt) < 1e-12
            add(app, "Table 2", nm, pt, {s: G[ka][1][s] - G[kb][1][s] for s in Ws}, (q.share_ge3_lo, q.share_ge3_hi))

        # H1: mean over usable calls of d_ms; weights on all evaluated calls
        U = h1[h1.app == app].set_index("call_id").reindex(ids)
        u = U.usable.fillna(False).astype(bool).to_numpy(float)
        d = np.nan_to_num(U.d_ms.to_numpy(float))
        with np.errstate(all="ignore"):
            arrs = {s: (W @ (u * d)) / (W @ u) for s, W in Ws.items()}
        hr = pd.read_csv(MAIN / "h1_timing.csv").set_index("app").loc[app]
        pt = float((u * d).sum() / u.sum())
        assert abs(pt - hr.d_ms) < 1e-9
        add(app, "H1", "pre-onset - control iat_std (ms)", pt, arrs, (hr.d_ms_lo, hr.d_ms_hi))

        # transfer: target app = app; clusters over the target's calls (the transfer call set = RTP-eligible)
        assert tr[0][(app, "order")] == ids
        trp = pd.read_csv(Path("results/transfer") / "transfer.csv")
        for cond in ("in-app", "transfer"):
            acc = [[D[(app, "parts")][(cond, "fa10")][c] for c in ids] for D in tr]
            pts = [float(c29.metric_arrays(pl, np.ones((1, len(ids))))["share_ge3"][0]) for pl in acc]
            arr = {s: np.nanmean(np.stack([c29.metric_arrays(pl, W)["share_ge3"] for pl in acc]), axis=0)
                   for s, W in Ws.items()}
            if cond == "in-app":
                ina = (np.mean(pts), arr)
            q = trp[(trp.target == app) & (trp.condition == cond) & (trp.rule == "fa10")].iloc[0]
            assert abs(q.share_ge3 - np.mean(pts)) < 1e-12
            add(app, "Transfer", f"{cond} (fa10)", np.mean(pts), arr, (q.share_ge3_lo, q.share_ge3_hi))
            if cond == "transfer":
                add(app, "Transfer", "transfer - in-app", np.mean(pts) - ina[0], {s: arr[s] - ina[1][s] for s in Ws},
                    (q.share_ge3_vs_inapp_lo, q.share_ge3_vs_inapp_hi))

    T = pd.DataFrame(rows)

    def dec(lo, hi):
        return "above 0" if lo > 0 else "below 0" if hi < 0 else "includes 0"
    T["reported_decision"] = [dec(a, b) for a, b in zip(T.reported_lo, T.reported_hi)]
    for s in SCHEMES:
        T[f"{s}_decision"] = [dec(a, b) for a, b in zip(T[f"{s}_lo"], T[f"{s}_hi"])]
    T["check_call_equals_reported"] = (np.isclose(T.call_lo, T.reported_lo) & np.isclose(T.call_hi, T.reported_hi))
    for s in ("profile", "throughput", "recording"):
        T[f"{s}_verdict"] = np.where(T[f"{s}_decision"] == T.reported_decision, "unchanged", "changed")
    OUT.mkdir(parents=True, exist_ok=True)
    T.to_csv(OUT / "t1_cluster_bootstrap.csv", index=False)
    (OUT / "t1_cluster_bootstrap_meta.json").write_text(json.dumps(Q.provenance(dict(
        task="T1", schemes=SCHEMES, blocks=N_BLOCKS, bootstrap_seed=cv.BOOT_SEED, clusters=meta_cl,
        wall_clock_s=round(time.time() - t0, 1))), indent=2, default=str))
    pd.set_option("display.width", 250)
    print(T.round(4)[["app", "block", "quantity", "estimate", "reported_lo", "reported_hi", "call_lo", "call_hi",
                "profile_lo", "profile_hi", "throughput_lo", "throughput_hi", "recording_lo", "recording_hi",
                "check_call_equals_reported", "profile_verdict", "throughput_verdict", "recording_verdict"]]
          .to_string(index=False))


if __name__ == "__main__":
    main()
