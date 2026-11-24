"""R2 / T11 of docs/FINAL_EXPERIMENTS_PROTOCOL.md: how fast do delay, receive rate and video quality react to a sudden
capacity drop? Public emulated dataset of the ACM MMSys 2024 bandwidth-estimation challenge (calls with ground-truth
bottleneck capacity). Standalone (numpy, pandas only) so it can run isolated on downloaded data: python -I.

One step = 60 ms. Fields: true_capacity (bps), video_quality (0-5; missing skipped), observations[0] = receive rate
of the most recent 60 ms interval (bps), observations[40] = delay of that interval (ms).
Step drop at t0: capacity changes between t0-1 and t0; capacity at t0 and the median of the next 5 s are <= 50% of
the median of the previous 5 s; no other such step drop (>= 50%) in the previous 10 s; complete data for 5 s before and 10 s after.
Reaction times from t0, searched within 10 s, each condition held for >= 3 consecutive steps (time of the first):
  delay rise        delay >= pre-drop 5 s median + 50 ms
  receive-rate fall receive rate < 70% of the pre-drop 5 s median
  quality drop      video quality < pre-drop 5 s median - 0.5
Placebo (noise floor): the same detectors from the first point >= 10 s into a call that is >= 10 s from every capacity
change (one per call where available). Statistics: median time and call-level bootstrap CI (B = 2000, seed 12345; drops
of a call resampled together), share reached within 1 s, censored share, counts.

Usage: python -I 58_mmsys_observation_limit.py --data <folder with emulated_dataset_chunk_*.zip> --out <results dir>
Outputs: <out>/r2_mmsys_drops.csv (per drop / placebo point), <out>/r2_mmsys_summary.csv, <out>/r2_mmsys_meta.json
"""
import argparse
import datetime
import json
import platform
import subprocess
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

STEP = 0.06
W5, W10 = 83, 167          # 5 s and 10 s in 60 ms steps
PERSIST = 3
B, SEED = 2000, 12345


def first_persistent(cond):
    run = 0
    for i, ok in enumerate(cond):
        run = run + 1 if ok else 0
        if run >= PERSIST:
            return i - PERSIST + 1
    return None


def reactions(rate, delay, vq, t0):
    pre = slice(t0 - W5, t0)
    post = slice(t0, t0 + W10)
    out = {}
    d0, r0 = np.nanmedian(delay[pre]), np.nanmedian(rate[pre])
    q_pre = vq[pre]
    q0 = np.nanmedian(q_pre) if np.isfinite(q_pre).sum() >= 10 else np.nan
    with np.errstate(invalid="ignore"):
        conds = {"delay_rise": delay[post] >= d0 + 50.0, "rate_fall": rate[post] < 0.7 * r0,
                 "quality_drop": (vq[post] < q0 - 0.5) if np.isfinite(q0) else None}
    for k, c in conds.items():
        if c is None:
            out[k] = np.nan                     # quality not measurable (too few values before t0)
            out[f"{k}_censored"] = np.nan
            continue
        i = first_persistent(np.nan_to_num(c, nan=0).astype(bool))
        out[k] = np.nan if i is None else i * STEP
        out[f"{k}_censored"] = i is None
    return out


def analyse_call(name, d):
    cap = np.asarray(d["true_capacity"], float)
    obs = d["observations"]
    rate = np.array([o[0] for o in obs], float)
    delay = np.array([o[40] for o in obs], float)
    vq = np.array([np.nan if v is None else v for v in d["video_quality"]], float)
    n = len(cap)
    ch = np.flatnonzero(np.diff(cap) != 0) + 1                  # first step of a new capacity value
    ch = ch[np.isfinite(cap[ch]) & np.isfinite(cap[ch - 1])]
    rows = []
    for t0 in ch:
        if t0 < W10 or t0 + W10 > n:
            continue
        before, after = cap[t0 - W5:t0], cap[t0:t0 + W5]
        if not (np.isfinite(before).all() and np.isfinite(cap[t0:t0 + W10]).all()):
            continue
        mb = np.median(before)
        if not (cap[t0] <= 0.5 * mb and np.median(after) <= 0.5 * mb):
            continue
        prev = ch[(ch < t0) & (ch >= t0 - W10)]          # no other step drop (>= 50%) in the previous 10 s
        if any(p >= W5 and cap[p] <= 0.5 * np.median(cap[p - W5:p]) for p in prev):
            continue
        rows.append(dict(call=name, kind="drop", t0_s=t0 * STEP, cap_before_kbps=mb / 1e3,
                         cap_after_kbps=np.median(after) / 1e3, **reactions(rate, delay, vq, t0)))
    allch = np.flatnonzero(np.diff(cap) != 0) + 1
    for t in range(W10, n - W10):
        if np.all(np.abs(allch - t) >= W10) and np.isfinite(cap[t - W5:t + W10]).all():
            rows.append(dict(call=name, kind="placebo", t0_s=t * STEP, cap_before_kbps=np.median(cap[t - W5:t]) / 1e3,
                             cap_after_kbps=np.median(cap[t:t + W5]) / 1e3, **reactions(rate, delay, vq, t)))
            break
    return rows, len(cap)


def boot_median(df, col):
    calls = df.call.unique()
    idx = {c: np.flatnonzero(df.call.to_numpy() == c) for c in calls}
    x = df[col].to_numpy(float)
    cen = df[f"{col}_censored"].to_numpy()
    rng = np.random.default_rng(SEED)
    meds = []
    for _ in range(B):
        pick = np.concatenate([idx[c] for c in rng.choice(calls, len(calls), replace=True)])
        v = np.where(cen[pick] == True, np.inf, x[pick])          # censored = beyond 10 s
        v = v[~np.isnan(v)]
        meds.append(np.median(v) if len(v) else np.nan)
    return np.nanpercentile(meds, [2.5, 97.5])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0, help="stop after this many calls (0 = all)")
    ap.add_argument("--remote-sample", type=int, default=0,
                    help="read a uniform random sample of this many calls from the public archives by HTTP range "
                         "requests (seed 2024; registered deviation) instead of local zip files")
    a = ap.parse_args()
    t_start = time.time()
    rows, ncalls, nsteps, bad = [], 0, 0, 0
    if a.remote_sample:
        from concurrent.futures import ThreadPoolExecutor
        from remote_zip import list_members, read_member
        base_url = "https://dnschallengepublic.blob.core.windows.net/bwechallenge-2023/emulated_dataset/"
        members = []
        for i in range(3):
            url = f"{base_url}emulated_dataset_chunk_{i}.zip"
            members += [(url, f"chunk_{i}", m) for m in sorted(list_members(url), key=lambda m: m.filename)
                        if m.filename.endswith(".json")]
        pick = np.sort(np.random.default_rng(2024).choice(len(members), a.remote_sample, replace=False))
        chosen = [members[i] for i in pick]
        Path(a.out).mkdir(parents=True, exist_ok=True)
        pd.DataFrame([dict(archive=c, member=m.filename) for _, c, m in chosen]).to_csv(
            Path(a.out) / "r2_mmsys_sample.csv", index=False)
        print(f"{len(members)} calls in the archives; sample of {len(chosen)}", flush=True)

        def one(item):
            url, chunk, info = item
            try:
                return analyse_call(f"{chunk}/{info.filename}", json.loads(read_member(url, info)))
            except Exception:
                return None
        with ThreadPoolExecutor(8) as ex:
            for j, res in enumerate(ex.map(one, chosen)):
                if res is None:
                    bad += 1
                else:
                    rows += res[0]
                    ncalls += 1
                    nsteps += res[1]
                if (j + 1) % 50 == 0:
                    print(f"  {j + 1}/{len(chosen)} calls ({time.time() - t_start:.0f} s)", flush=True)
    for z in ([] if a.remote_sample else sorted(Path(a.data).glob("emulated_dataset_chunk_*.zip"))):
        with zipfile.ZipFile(z) as zf:
            for nm in zf.namelist():
                if not nm.endswith(".json"):
                    continue
                try:
                    d = json.loads(zf.read(nm))
                    r, ns = analyse_call(f"{z.stem}/{nm}", d)
                except Exception:
                    bad += 1
                    continue
                rows += r
                ncalls += 1
                nsteps += ns
                if a.limit and ncalls >= a.limit:
                    break
        if a.limit and ncalls >= a.limit:
            break
    D = pd.DataFrame(rows)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    D.to_csv(out / "r2_mmsys_drops.csv", index=False)
    summ = []
    for kind, g in D.groupby("kind"):
        for col in ("delay_rise", "rate_fall", "quality_drop"):
            sub = g[g[f"{col}_censored"].notna()]
            if not len(sub):
                continue
            v = np.where(sub[f"{col}_censored"] == True, np.inf, sub[col])
            lo, hi = boot_median(sub, col)
            summ.append(dict(kind=kind, measure=col, events=len(sub), calls=sub.call.nunique(),
                             median_s=float(np.median(v)), median_lo=lo, median_hi=hi,
                             share_within_1s=float(np.mean(v <= 1.0)), share_within_3s=float(np.mean(v <= 3.0)),
                             share_censored=float(np.mean(np.isinf(v)))))
    S = pd.DataFrame(summ)
    S.to_csv(out / "r2_mmsys_summary.csv", index=False)
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                                cwd=Path(__file__).resolve().parent).stdout.strip()
    except Exception:
        commit = ""
    (out / "r2_mmsys_meta.json").write_text(json.dumps(dict(
        task="R2", created=datetime.datetime.now().isoformat(timespec="seconds"), git_commit=commit,
        python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__, calls=ncalls,
        unreadable_files=bad, hours=nsteps * STEP / 3600, bootstrap=B, seed=SEED, step_s=STEP,
        wall_clock_s=round(time.time() - t_start, 1)), indent=2))
    pd.set_option("display.width", 220)
    print(f"{ncalls} calls ({nsteps * STEP / 3600:.0f} h), {bad} unreadable; drops {int((D.kind == 'drop').sum())} "
          f"in {D[D.kind == 'drop'].call.nunique()} calls")
    print(S.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
