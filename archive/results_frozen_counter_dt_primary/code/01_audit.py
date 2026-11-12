"""Item 1 -- data/feasibility audit. One row per (dataset, app).

Reports: calls loaded / failed, labelled hours, % missing and zero-fps seconds, RTP availability,
timestamp-alignment diagnostics, and the number of degradation onsets under the PRIMARY event
definition (>=40% drop from a stable baseline, 2 consecutive 1-Hz samples).

Usage: python 01_audit.py --manifest manifest.csv --out results/
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import qoe_common as Q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", default="results")
    ap.add_argument("--cache", default="cache")
    ap.add_argument("--client-ip", default=None, help="override automatic client-IP guess")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    man = Q.read_manifest(a.manifest)
    calls, fails = Q.load_all(man, a.cache, with_rtp=True, client_ip=a.client_ip)
    if fails:
        pd.DataFrame(fails, columns=["call_id", "error"]).to_csv(out / "audit_load_failures.csv", index=False)
        print(f"!! {len(fails)} calls failed to load (see audit_load_failures.csv); first: {fails[0]}")

    per_call = []
    for c in calls:
        on, en, _ = Q.detect_events(c.fps, Q.PRIMARY)
        f = c.fps
        per_call.append(dict(
            dataset=c.dataset, app=c.app, call_id=c.call_id, group=c.group,
            seconds=len(f), pct_nan=100 * np.isnan(f).mean(), pct_zero=100 * np.nanmean(f == 0),
            rtp_frac=c.meta["rtp_frac"], has_rtp_cols=c.meta["has_rtp_cols"],
            direction=c.meta["direction"], align=c.meta["align"], pkt_cover=c.meta["pkt_cover"],
            best_lag=c.meta["best_lag"], corr_lag0=c.meta["corr_lag0"], events=len(on)))
    pc = pd.DataFrame(per_call)
    pc.to_csv(out / "audit_per_call.csv", index=False)

    rows = []
    for (ds, app), g in pc.groupby(["dataset", "app"]):
        listed = int(((man.dataset == ds) & (man.app == app)).sum())
        rows.append(dict(
            dataset=ds, app=app, calls_listed=listed, calls_loaded=len(g),
            groups=g["group"].nunique(), hours=g["seconds"].sum() / 3600,
            pct_zero_fps=float(np.average(g["pct_zero"], weights=g["seconds"])),
            rtp_ok_pct=100 * float(((g["rtp_frac"] >= 0.9) & g["has_rtp_cols"]).mean()),
            lag_ne0_pct=100 * float((g["best_lag"].fillna(0) != 0).mean()),
            align_assumed_pct=100 * float((g["align"] == "assumed").mean()),
            calls_with_event=int((g["events"] > 0).sum()), events=int(g["events"].sum()),
            events_per_hour=g["events"].sum() / (g["seconds"].sum() / 3600)))
    tab = pd.DataFrame(rows)
    tab["enough_for_CI(>=20 calls w/ event)"] = tab["calls_with_event"] >= 20
    tab.to_csv(out / "audit_table.csv", index=False)

    small = tab[["dataset", "app", "calls_loaded", "hours", "rtp_ok_pct", "calls_with_event", "events"]].copy()
    small.columns = ["dataset", "app", "calls", "hours", "RTP_ok_pct", "calls_w_event", "events"]
    (out / "audit_table.tex").write_text(Q.df_to_tex(
        small, "Data audit (primary event definition: drop of $\\geq$40\\% for $\\geq$2 s).", "tab:audit"))
    print(tab.to_string(index=False))
    print("\nChecks to read by eye:\n"
          " - lag_ne0_pct high  -> label/packet clocks may be misaligned (see best_lag in audit_per_call.csv)\n"
          " - align_assumed_pct -> alignment could not be verified (no absolute timestamps)\n"
          " - rtp_ok_pct low    -> RTP-enhanced setting not available for that app\n"
          " - direction=unknown -> client IP not found; pass --client-ip")


if __name__ == "__main__":
    main()
