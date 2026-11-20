"""Download the vcaml in-lab data (SHA-256 checked), build the IP/UDP features and write the benchmark files.

    python benchmark/prepare.py --dest <folder outside the repository>

Writes benchmark/data/: labels_<app>.csv (call_id, second, fps: aligned received frame rate), features_<app>.csv.gz
(call_id, second, 32 IP/UDP features), folds.csv (app, draw, call_id, test_fold). Uses the v2 pipeline of this
repository for download, parsing and features. Meet and Teams, the 299 and 289 calls of the main grid.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
V2 = HERE.parent / "v2"
APPS = ("meet", "teams")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dest", required=True, help="folder for the raw data and the feature cache")
    ap.add_argument("--zip", help="an already downloaded in_lab_data.zip")
    ap.add_argument("--out", default=str(HERE / "data"))
    ap.add_argument("--cache", help="feature-cache prefix (default <dest>/cache/vcaml_cache; QOE_CACHE of v2)")
    a = ap.parse_args()
    dest = Path(a.dest).resolve()
    if not (HERE.parent / "manifest.csv").exists():
        cmd = [sys.executable, str(V2 / "download_data.py"), "--dest", str(dest)] + (["--zip", a.zip] if a.zip else [])
        subprocess.run(cmd, check=True)
    os.environ["QOE_CACHE"] = a.cache or str(dest / "cache" / "vcaml_cache")
    Path(os.environ["QOE_CACHE"]).parent.mkdir(parents=True, exist_ok=True)
    os.chdir(V2)
    sys.path.insert(0, str(V2))
    import final_common as F
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    folds = pd.read_csv(V2 / "results" / "final" / "folds.csv")
    keep = []
    for app in APPS:
        base, _, cids, cols = F.s42.load_app(app, "ipudp", F.CACHE)
        lab, fea = [], []
        for c in sorted(cids):
            d = base[c]
            lab.append(pd.DataFrame(dict(call_id=c, second=range(d["n"]), fps=d["fps"])))
            X = pd.DataFrame(d["X"], columns=cols)
            X.insert(0, "second", range(d["n"]))
            X.insert(0, "call_id", c)
            fea.append(X)
        pd.concat(lab).to_csv(out / f"labels_{app}.csv", index=False)
        pd.concat(fea).to_csv(out / f"features_{app}.csv.gz", index=False, float_format="%.10g")
        f = folds[(folds.experiment == "main grid") & (folds.app == app) & folds.call_id.isin(cids)]
        assert f.call_id.nunique() == len(cids), f"{app}: fold file does not cover every call"
        keep.append(f[["app", "draw", "call_id", "test_fold"]])
        print(f"{app}: {len(cids)} calls written")
    pd.concat(keep).to_csv(out / "folds.csv", index=False)
    print(f"benchmark data in {out}")


if __name__ == "__main__":
    main()
