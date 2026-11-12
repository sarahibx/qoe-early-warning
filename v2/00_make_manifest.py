"""Build manifest.csv by pairing packet CSVs with their label files.

Usage:  python 00_make_manifest.py --data-root data/ --out manifest.csv
ALWAYS open the result and eyeball the pairing, app and dataset columns before
running anything else: the guesses are based on file/folder names only.

Pairing rule: in the same folder, a label file (.json, or *label*.csv) with the same stem
(ignoring a trailing _label/_labels/_webrtc/_stats), else the only label file in that folder.
"""
import argparse
import re
from pathlib import Path

import pandas as pd

APPS = {"meet": "meet", "teams": "teams", "webex": "webex"}
DATASETS = {"in_lab": "in_lab", "inlab": "in_lab", "real_world": "real_world", "realworld": "real_world"}


def guess(path: Path, table: dict, default="unknown") -> str:
    s = str(path).lower().replace("-", "_")
    for k, v in table.items():
        if k in s:
            return v
    return default


def stem_key(p: Path) -> str:
    return re.sub(r"[_-]?(labels?|webrtc|stats|internals|qoe)$", "", p.stem.lower())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--out", default="manifest.csv")
    a = ap.parse_args()
    root = Path(a.data_root)

    labels = [p for p in root.rglob("*.json")] + [p for p in root.rglob("*.csv") if "label" in p.stem.lower()]
    label_set = set(labels)
    nets = [p for p in root.rglob("*.csv") if p not in label_set]

    by_dir: dict[Path, list[Path]] = {}
    for l in labels:
        by_dir.setdefault(l.parent, []).append(l)

    rows, unpaired = [], []
    for n in sorted(nets):
        cands = by_dir.get(n.parent, [])
        match = [l for l in cands if stem_key(l) == stem_key(n)]
        if not match and len(cands) == 1:
            match = cands
        if len(match) != 1:
            unpaired.append(n)
            continue
        rows.append(dict(call_id=f"{guess(n, DATASETS)}_{guess(n, APPS)}_{n.stem}", dataset=guess(n, DATASETS),
                         app=guess(n, APPS), group="",
                         net_csv=str(n.resolve()),
                         label_path=str(match[0].resolve())))
    m = pd.DataFrame(rows)
    if len(m):
        dup = m.groupby("call_id").cumcount()          # make ids unique if stems repeat across folders
        m["call_id"] = [c if d == 0 else f"{c}_{d}" for c, d in zip(m["call_id"], dup)]
        m["group"] = m["call_id"]    # edit if several traces share one impairment script
    m.to_csv(a.out, index=False)
    print(f"wrote {a.out}: {len(m)} paired calls; {len(unpaired)} packet CSVs left unpaired")
    for u in unpaired[:10]:
        print("  unpaired:", u)
    print("net_csv/label_path in the manifest are absolute, so --data-root can point anywhere"
          " (e.g. a folder outside this repo) and manifest.csv can live wherever is convenient.")
    if len(m):
        print(m.groupby(["dataset", "app"]).size().to_string())


if __name__ == "__main__":
    main()
