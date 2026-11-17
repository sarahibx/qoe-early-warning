"""T12: runs.json (provenance of every final-report run) and folds.csv (the five saved fold assignments).

runs.json: one entry per *_meta.json under results/final (and the main-grid, transfer and sensitivity metas), with
commit hash, dirty flag, creation time, command line, seeds, model settings and wall-clock time where recorded.
folds.csv: test fold of every call in every fold draw, for the main grid (read from the score store, which reproduces
05_cv_eval.py) and for the transfer experiment (union-profile folds, rebuilt with the same seeds).

Usage (from v2/): python 53_runs_manifest.py   -> results/final/runs.json, results/final/folds.csv
"""
import importlib.util
import json
from pathlib import Path

import pandas as pd

import cv_helpers as H
import final_common as F

KEYS = ("created", "git_commit", "git_dirty", "argv", "seeds", "seed", "bootstrap", "bootstrap_seed",
        "fold_draw_seeds", "model", "wall_clock_s", "task", "python", "numpy", "pandas", "sklearn", "torch")


def main():
    runs = []
    for root in ("results/final", "results/main", "results/transfer", "results/sensitivity", "results/ablation",
                 "results/matched"):
        for p in sorted(Path(root).rglob("*_meta.json")):
            try:
                m = json.loads(p.read_text())
            except Exception:
                continue
            runs.append(dict(file=str(p).replace("\\", "/"), **{k: m[k] for k in KEYS if k in m}))
    for t in ("results/main/timings.csv", "results/final/scores/timings.csv"):
        if Path(t).exists():
            runs.append(dict(file=t, note="wall-clock seconds per run (one row per run)"))
    (F.OUT / "runs.json").write_text(json.dumps(runs, indent=1, default=str))

    rows = []
    for app in ("meet", "teams"):
        for r in F.DRAWS:
            st = F.load_store(app, "ipudp", r)
            rows += [dict(experiment="main grid", app=app, draw=r, seed=2000 + r, call_id=c, test_fold=k)
                     for c, k in st["fold_of"].items()]
    import numpy as np                                   # Webex: no score store; same fold builder and seeds
    wb, ge, cids, _ = F.s42.load_app("webex", "ipudp", F.CACHE)
    for r in F.DRAWS:
        folds = F.cv.make_folds(ge, np.random.default_rng(2000 + r), F.cv.K)
        k_of = {g: i for i, f in enumerate(folds) for g in f}
        rows += [dict(experiment="main grid", app="webex", draw=r, seed=2000 + r, call_id=c,
                      test_fold=k_of[wb[c]["key"]]) for c in cids]
    spec = importlib.util.spec_from_file_location("t34", Path(__file__).with_name("34_transfer.py"))
    t34 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(t34)
    base = t34.build("../manifest.csv", F.CACHE)
    ids = {a: [c for c in base if base[c]["app"] == a] for a in t34.APPS}
    for T in t34.APPS:
        for r in F.DRAWS:
            fo = H.folds_for(ids["meet"] + ids["teams"], base, seed=2000 + r, balance_ids=ids[T])
            rows += [dict(experiment=f"transfer, target {T}", app=base[c]["app"], draw=r, seed=2000 + r, call_id=c,
                          test_fold=k) for c, k in fo.items()]
    pd.DataFrame(rows).to_csv(F.OUT / "folds.csv", index=False)
    print(f"runs.json: {len(runs)} entries; folds.csv: {len(rows)} rows")


if __name__ == "__main__":
    main()
