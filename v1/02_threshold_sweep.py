"""Item 3 -- how many events does each variant of the event definition produce?

Labels are 1 Hz, so "persist for 2 s" means two consecutive samples, and a 1 s horizon
is a single step on that grid. Both facts are stated in the report text.

Corrected pipeline (default): in-lab calls, counter-based fps (variant cache "down"), calibrated label
shift 1. `--variant combined --label-shift 0 --dataset all` reproduces the original sweep.

Usage: python 02_threshold_sweep.py --manifest manifest.csv --out results/ --cache <dir>
"""
import argparse
from pathlib import Path

import pandas as pd

import qoe_common as Q


def variants():
    for drop in (0.30, 0.40, 0.50):
        for persist in (2, 3):
            yield Q.EventDef(f"rel drop>={int(drop * 100)}%, {persist}s", "relative", drop=drop, persist=persist)
    for persist in (2, 3):
        yield Q.EventDef(f"fixed <15 fps, {persist}s", "fixed", fixed_fps=15.0, persist=persist)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", default="results")
    ap.add_argument("--cache", default="cache")
    ap.add_argument("--dataset", default="in_lab", help="in_lab, real_world or all")
    Q.add_variant_args(ap)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    man = Q.read_manifest(a.manifest)
    if a.dataset != "all":
        man = man[man.dataset == a.dataset]
    calls, fails = Q.load_all(man, a.cache, variant=a.variant)
    if fails:
        print(f"!! {len(fails)} calls failed to load; first: {fails[0]}")

    rows = []
    for ed in variants():
        for app in sorted({c.app for c in calls}):
            cs = [c for c in calls if c.app == app]
            ev = [len(Q.detect_events(Q.shift_labels(c.fps, a.label_shift), ed)[0]) for c in cs]
            hrs = sum(len(c.fps) for c in cs) / 3600
            rows.append(dict(variant=ed.name, app=app, calls=len(cs), calls_with_event=sum(e > 0 for e in ev),
                             events=sum(ev), events_per_hour=sum(ev) / hrs if hrs else float("nan")))
    df = pd.DataFrame(rows)
    df.to_csv(out / "threshold_sweep.csv", index=False)
    wide = df.pivot(index="variant", columns="app", values="events").reset_index()
    print(df.to_string(index=False))
    (out / "threshold_sweep.tex").write_text(Q.df_to_tex(
        wide, "Number of onsets per application for each event-definition variant "
        "(1 Hz labels; persistence in consecutive samples).", "tab:sweep", floatfmt="{:.0f}"))


if __name__ == "__main__":
    main()
