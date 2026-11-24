"""Download the vcaml in-lab release, verify it, extract it and build ../manifest.csv (the data are not shipped).

Source: the in-lab archive published by the vcaml authors (https://github.com/noise-lab/vcaml, README "Download";
Google Drive file id below). The archive used for every result in this repository has the SHA-256 below; the
script stops if the download differs. vcaml states no licence: do not redistribute the data, cite the vcaml paper.

Usage (from v2/):  python download_data.py --dest <folder outside the repository>
  needs `pip install gdown` for the download; with --zip <path> an already downloaded archive is used instead.
Then: QOE_CACHE=<cache dir> PY=python VCAML_DATA=<dest> bash reproduce_final.sh
"""
import argparse
import hashlib
import subprocess
import sys
import zipfile
from pathlib import Path

DRIVE_ID = "1XmFqwCKzdJtYg7TQHS8gCvA5CeI_499P"
SHA256 = "22ab635634fadde232e3ede09705030777c01f9adb554e36f224461b97d4d453"
SIZE = 200160956


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", required=True, help="folder for the data (outside the repository)")
    ap.add_argument("--zip", help="use this already downloaded in_lab_data.zip")
    ap.add_argument("--no-manifest", action="store_true")
    a = ap.parse_args()
    dest = Path(a.dest).resolve()
    if Path(__file__).resolve().parent.parent in dest.parents:
        sys.exit("--dest must be outside the repository (the data must not be committed)")
    dest.mkdir(parents=True, exist_ok=True)
    z = Path(a.zip) if a.zip else dest / "in_lab_data.zip"
    if not z.exists():
        try:
            import gdown
        except ImportError:
            sys.exit(f"pip install gdown, or download https://drive.google.com/file/d/{DRIVE_ID}/view by hand and "
                     f"pass --zip <file>")
        gdown.download(id=DRIVE_ID, output=str(z), quiet=False)
    digest = sha256(z)
    if digest != SHA256:
        sys.exit(f"{z}: SHA-256 {digest} (size {z.stat().st_size}) differs from the archive used here "
                 f"({SHA256}, {SIZE} bytes); the results may not reproduce")
    print(f"verified {z} ({SIZE} bytes)")
    with zipfile.ZipFile(z) as zf:
        bad = [n for n in zf.namelist() if n.startswith(("/", "\\")) or ".." in Path(n).parts]
        if bad:
            sys.exit(f"unsafe paths in the archive: {bad[:3]}")
        zf.extractall(dest)
    print(f"extracted to {dest / 'in_lab_data'}")
    if not a.no_manifest:
        m = Path(__file__).resolve().parent.parent / "manifest.csv"
        subprocess.run([sys.executable, str(Path(__file__).with_name("00_make_manifest.py")), "--data-root",
                        str(dest), "--out", str(m)], check=True)
        print(f"manifest: {m} (absolute local paths; ignored by git)")


if __name__ == "__main__":
    main()
