"""Release check: replace home-directory prefixes (and so usernames) by '~' in every tracked text file.

Uses qoe_common.redact_paths' pattern (C:\\Users\\<name>, /c/Users/<name>, /home/<name>, /Users/<name>; not inside URLs).
Usage (from v2/): python scrub_paths.py            # list what would change
                  python scrub_paths.py --apply    # rewrite the files
                  python scrub_paths.py --check    # exit 1 if any tracked file still contains such a path
Only the working tree is changed; earlier commits keep their contents.
"""
import argparse
import subprocess
import sys
from pathlib import Path

from qoe_common import HOME_RE

ROOT = Path(__file__).resolve().parent.parent


def tracked():
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    return [ROOT / p for p in out.decode("utf-8").split("\0") if p]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    hits = 0
    for p in tracked():
        try:
            raw = p.read_bytes()
            text = raw.decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue                                   # binary or unreadable
        n = len(HOME_RE.findall(text))
        if not n:
            continue
        hits += 1
        print(f"{n:5d}  {p.relative_to(ROOT).as_posix()}")
        if a.apply:
            p.write_bytes(HOME_RE.sub("~", text).encode("utf-8"))
    print(f"{hits} files {'rewritten' if a.apply else 'contain a home-directory path'}")
    if a.check and hits:
        sys.exit(1)


if __name__ == "__main__":
    main()
