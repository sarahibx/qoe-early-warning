"""Build the per-call caches for the corrected feature variants (down, up, both) in one pass per call.

Each variant gets its own cache directory, <cache>_<variant> (qoe_common.cache_dir_for). The original
"combined" cache (<cache>) is left untouched. Calls are processed in parallel; failures are logged to
results/cache_build_failures_<dataset>.csv.

Usage: python 16_build_caches.py --manifest manifest.csv --cache <dir> [--dataset in_lab] [--workers 8]
"""
import argparse
import pickle
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

import qoe_common as Q

VARS = ("down", "up", "both")


def work(args):
    row, cache = args
    try:
        dirs = {v: Q.cache_dir_for(cache, v) for v in VARS}
        if all(Q.cache_file(dirs[v], row, False).exists() for v in VARS):
            return row["call_id"], None, None
        calls = Q.build_calls(row, False, VARS)
        for v, c in calls.items():
            Q.cache_file(dirs[v], row, False).write_bytes(pickle.dumps(c))
        m = calls["down"].meta
        return row["call_id"], None, dict(client_share=m.get("client_share"), flag_low=m.get("client_flag_low"),
                                          flag_tie=m.get("client_flag_tie"))
    except Exception as e:
        return row["call_id"], f"{type(e).__name__}: {e}", None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--dataset", default="in_lab")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    man = Q.read_manifest(a.manifest)
    man = man[man.dataset == a.dataset].reset_index(drop=True)
    for v in VARS:
        Q.cache_dir_for(a.cache, v).mkdir(parents=True, exist_ok=True)
    fails, done = [], 0
    with ProcessPoolExecutor(a.workers) as ex:
        futs = [ex.submit(work, (r.to_dict(), a.cache)) for _, r in man.iterrows()]
        for f in as_completed(futs):
            cid, err, _ = f.result()
            done += 1
            if err:
                fails.append(dict(call_id=cid, error=err))
            if done % 100 == 0:
                print(f"{done}/{len(man)} ({len(fails)} failed)", flush=True)
    pd.DataFrame(fails, columns=["call_id", "error"]).to_csv(Path("results") / f"cache_build_failures_{a.dataset}.csv", index=False)
    print(f"done: {done} calls, {len(fails)} failed")
    if fails:
        print(pd.DataFrame(fails).error.str.slice(0, 90).value_counts().head(8).to_string())


if __name__ == "__main__":
    main()
