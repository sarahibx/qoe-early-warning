"""SHA-256 of the data as used (task 7, protocol checklist): every packet CSV and WebRTC JSON in the manifest, and
the release archives in Downloads. A record only: no pipeline script computes or checks these.
Usage (from v2/): python scratch/data_checksums.py -> results/data_checksums.csv, results/data_checksums_archives.csv
"""
import hashlib
from pathlib import Path

import pandas as pd


def sha(p, buf=1 << 20):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while chunk := f.read(buf):
            h.update(chunk)
    return h.hexdigest()


man = pd.read_csv("../manifest.csv")
rows = []
for r in man.itertuples():
    for kind, p in (("net_csv", r.net_csv), ("label_json", r.label_path)):
        p = Path(p)
        rows.append(dict(call_id=r.call_id, dataset=r.dataset, app=r.app, kind=kind, file=p.name,
                         bytes=p.stat().st_size, sha256=sha(p)))
pd.DataFrame(rows).to_csv("results/data_checksums.csv", index=False)
dl = Path.home() / "Downloads"
arch = [dict(file=p.name, bytes=p.stat().st_size, sha256=sha(p))
        for p in sorted(dl.glob("*.zip")) if p.name.startswith(("in_lab_data", "real_world_data"))]
pd.DataFrame(arch).to_csv("results/data_checksums_archives.csv", index=False)
print(len(rows), "files;", pd.DataFrame(arch).to_string(index=False))
