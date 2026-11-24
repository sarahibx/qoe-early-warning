"""X1 step 1 of docs/FINAL_EXPERIMENTS_PROTOCOL.md: feasibility of the MMSys 2024 testbed (real-network Teams) data.
No model is run.

Sample: 1,500 calls, numpy seed 2026, uniform without replacement over the JSON members of the five archives (sorted by
archive, then name), read by HTTP range requests; the list is written before any label is read (--sample). Per call:
per-second video quality (mean of the 60 ms values in the second, >= 50% present), onsets at drops 0.5 (primary) and
1.0 (sensitivity) with the registered rule, label timing around onsets, call length, policy. A compact per-second
cache (last observation vector of each second, 150 values, and the mean of the 15 most-recent-60-ms values) is kept
for step 2 (<cache>_testbed.pkl, not in git).

Usage (from v2/): python 77_testbed_feasibility.py --sample ; ... --run ; ... --summary (tables only, from the CSVs)
Outputs: results/final/x1_testbed/x1_sample.csv, x1_calls.csv, x1_onsets.csv, x1_summary.csv, x1_features.csv (+ meta)
"""
import argparse
import json
import pickle
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

import final_common as F
from remote_zip import list_members, read_member

URL = "https://dnschallengepublic.blob.core.windows.net/bwechallenge-2023/testbed_dataset/testbed_dataset_chunk_{}.zip"
OUT = F.OUT / "x1_testbed"
N, SEED, STEP = 1500, 2026, 0.06
STARTUP, BASE_WIN, BASE_MIN, FLOOR, PERSIST = 10, 10, 5, 2.5, 2
DROPS = {0.5: 0.25, 1.0: 0.5}                     # drop -> recovery margin
FEATURES = ["receiving rate", "received packets", "received bytes", "queuing delay", "delay", "minimum seen delay",
            "delay ratio", "delay average-minimum difference", "packet inter-arrival time",
            "packet jitter (inter-arrival std)", "packet loss ratio", "average lost packets", "video packet share",
            "audio packet share", "probing packet share"]
GROUP = {**{i: "IP/UDP headers" for i in (0, 1, 2, 8, 9)}, **{i: "RTP headers" for i in (10, 11, 12, 13, 14)},
         **{i: "sender timestamps (endpoint only)" for i in (3, 4, 5, 6, 7)}}


def sample():
    members = []
    for i in range(5):
        members += [(i, m.filename) for m in sorted(list_members(URL.format(i)), key=lambda m: m.filename)
                    if m.filename.endswith(".json")]
    pick = np.sort(np.random.default_rng(SEED).choice(len(members), N, replace=False))
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([dict(archive=members[k][0], member=members[k][1]) for k in pick]).to_csv(OUT / "x1_sample.csv",
                                                                                         index=False)
    print(f"{len(members)} calls; sample of {N} written")


def per_second(d):
    vq = np.array([np.nan if v is None else v for v in d["video_quality"]], float)
    obs = np.asarray(d["observations"], np.float32)
    sec = np.floor(np.arange(len(vq)) * STEP + 1e-9).astype(int)
    n = sec.max() + 1
    q = np.full(n, np.nan)
    last = np.full((n, obs.shape[1]), np.nan, np.float32)
    mean15 = np.full((n, 15), np.nan, np.float32)
    for s in range(n):
        idx = np.flatnonzero(sec == s)
        v = vq[idx]
        if np.isfinite(v).mean() >= 0.5:
            q[s] = np.nanmean(v)
        last[s] = obs[idx[-1]]
        mean15[s] = obs[idx][:, 0::10].mean(0)
    return q, last, mean15


def onsets(q, drop, rec):
    n = len(q)
    deg = np.zeros(n, bool)
    bases = np.full(n, np.nan)
    stable = []
    for t in range(STARTUP, n):
        if np.isnan(q[t]):
            continue
        b = np.median(stable[-BASE_WIN:]) if len(stable) >= BASE_MIN else np.nan
        bases[t] = b
        flag = bool(np.isfinite(b) and b >= FLOOR and q[t] <= b - drop)
        deg[t] = flag
        if not flag:
            stable.append(q[t])
    on, t = [], 0
    while t < n:
        if deg[t]:
            u = t
            while u + 1 < n and deg[u + 1]:
                u += 1
            if u - t + 1 >= PERSIST:
                on.append((t, u))
            t = u + 1
        else:
            t += 1
    rows = []
    for a, b in on:
        base = bases[a]
        u = b
        while u + 1 < n and not np.isnan(q[u + 1]) and q[u + 1] <= base - rec:
            u += 1
        near = [s for s in range(max(0, a - 10), a) if np.isfinite(q[s]) and abs(q[s] - base) <= 0.1]
        rows.append(dict(t=a, baseline=base, episode_s=u - a + 1, min_quality=float(np.nanmin(q[a:u + 1])),
                         missing_near=bool(np.isnan(q[max(0, a - 3):min(n, a + 2)]).any()),
                         abrupt=bool(a >= 1 and np.isfinite(q[a - 1]) and q[a - 1] - q[a] >= 0.5),
                         s_from_last_at_baseline=(a - near[-1]) if near else np.nan))
    return rows


def one(item):
    arch, member = item
    infos = one.infos
    d = json.loads(read_member(URL.format(arch), infos[(arch, member)]))
    q, last, mean15 = per_second(d)
    call = f"{arch}/{member}"
    rows = {drop: onsets(q, drop, rec) for drop, rec in DROPS.items()}
    on_t = [r["t"] for r in rows[0.5]]
    near = np.zeros(len(q), bool)
    for t in on_t:
        near[max(0, t - 5):t + 6] = True
    info = dict(call=call, number=int(member.split(".")[0]), policy=d["policy_id"], seconds=len(q),
                missing_share=float(np.isnan(q).mean()), missing_near_onsets=float(np.isnan(q[near]).mean())
                if near.any() else np.nan, median_quality=float(np.nanmedian(q)) if np.isfinite(q).any() else np.nan,
                onsets_05=len(rows[0.5]), onsets_10=len(rows[1.0]))
    return info, [dict(call=call, policy=d["policy_id"], drop=drop, **r) for drop, rr in rows.items() for r in rr], \
        (call, dict(q=q.astype(np.float32), last=last, mean15=mean15, policy=d["policy_id"]))


def run():
    t0 = time.time()
    S = pd.read_csv(OUT / "x1_sample.csv")
    infos = {}
    for i in range(5):
        for m in list_members(URL.format(i)):
            infos[(i, m.filename)] = m
    one.infos = infos
    calls, ons, cache = [], [], {}
    with ThreadPoolExecutor(8) as ex:
        for j, (c, o, (cid, d)) in enumerate(ex.map(one, list(zip(S.archive, S.member)))):
            calls.append(c)
            ons += o
            cache[cid] = d
            if (j + 1) % 100 == 0:
                print(f"  {j + 1}/{len(S)} calls ({time.time() - t0:.0f} s)", flush=True)
    Path(f"{F.CACHE}_testbed.pkl").write_bytes(pickle.dumps(cache))
    C, O = pd.DataFrame(calls), pd.DataFrame(ons)
    C.to_csv(OUT / "x1_calls.csv", index=False)
    O.to_csv(OUT / "x1_onsets.csv", index=False)
    summarise(C, O, t0)


def summarise(C=None, O=None, t0=None):
    """Summary tables from the per-call and per-onset files (no data is re-read)."""
    t0 = time.time() if t0 is None else t0
    C = pd.read_csv(OUT / "x1_calls.csv") if C is None else C
    O = pd.read_csv(OUT / "x1_onsets.csv") if O is None else O
    top = C.policy.value_counts().idxmax()
    rows = []
    groups = [("all policies (primary)", C)] + [(f"policy {p}" + (" (secondary: most calls)" if p == top else ""),
                                                 g) for p, g in sorted(C.groupby("policy"))]
    for name, g in groups:
        o = O[O.call.isin(g.call)]
        r = dict(group=name, calls=len(g), seconds_median=g.seconds.median(), seconds_p10=g.seconds.quantile(.1),
                 seconds_p90=g.seconds.quantile(.9), missing_share=g.missing_share.mean())
        for drop, col in ((0.5, "onsets_05"), (1.0, "onsets_10")):
            oo = o[o["drop"] == drop]
            r.update({f"onsets_{drop}": int(g[col].sum()), f"calls_with_onset_{drop}": int((g[col] > 0).sum()),
                      f"share_missing_near_{drop}": float(oo.missing_near.mean()) if len(oo) else np.nan,
                      f"share_abrupt_{drop}": float(oo.abrupt.mean()) if len(oo) else np.nan,
                      f"median_s_from_baseline_{drop}": float(oo.s_from_last_at_baseline.median()) if len(oo) else np.nan,
                      f"median_episode_s_{drop}": float(oo.episode_s.median()) if len(oo) else np.nan})
        r["missing_near_onsets"] = float(g.missing_near_onsets.mean())
        r["bar_met"] = bool(r["onsets_0.5"] >= 100 and r["calls_with_onset_0.5"] >= 50) if name.startswith("all") else None
        rows.append(r)
    T = pd.DataFrame(rows)
    T.to_csv(OUT / "x1_summary.csv", index=False)
    pd.DataFrame([dict(feature=f, index=i, observations=f"{10 * i}-{10 * i + 9}", group=GROUP[i])
                  for i, f in enumerate(FEATURES)]).to_csv(OUT / "x1_features.csv", index=False)
    blocks = C.number // 100
    F.write_meta(OUT / "x1_meta.json", "X1 step 1", t0, dict(
        sample=N, seed=SEED, distinct_call_blocks=int(blocks.nunique()), node_pairs="not identifiable (no node identifiers)",
        x1_onset_rule=dict(label="per-second mean of 60 ms video quality (>= 50% present)", startup=STARTUP,
                           base_win=BASE_WIN, base_min=BASE_MIN, base_floor=FLOOR, persist=PERSIST,
                           drop_to_recovery_margin={str(k): v for k, v in DROPS.items()}, label_shift=0),
        note="'constants' are the vcaml defaults of final_common and do not apply to X1"))
    pd.set_option("display.width", 250)
    print(T.round(3).T.to_string())
    print("blocks of 100 call numbers:", blocks.nunique())


def diagnose():
    """Post hoc, descriptive (added after the summary): where missing seconds fall, the quality scale, and how onsets
    spread over calls and blocks. Reads the per-second cache and the CSVs."""
    D = pickle.loads(Path(f"{F.CACHE}_testbed.pkl").read_bytes())
    C, O = pd.read_csv(OUT / "x1_calls.csv"), pd.read_csv(OUT / "x1_onsets.csv")
    miss, tot, first, inner = np.zeros(10), np.zeros(10), [], []
    for d in D.values():
        m = np.isnan(d["q"])
        np.add.at(miss, np.minimum(np.arange(len(m)) * 10 // len(m), 9), m)
        np.add.at(tot, np.minimum(np.arange(len(m)) * 10 // len(m), 9), 1)
        v = np.flatnonzero(~m)
        first.append(v[0] if len(v) else len(m))
        inner.append(m[v[0]:v[-1] + 1].mean() if len(v) else np.nan)
    q = np.concatenate([d["q"][np.isfinite(d["q"])] for d in D.values()])
    o5 = O[O["drop"] == 0.5]
    per = o5.groupby("call").size().sort_values(ascending=False)
    blk = C.assign(b=C.number // 100).groupby("b").onsets_05.sum()
    rows = [dict(item=f"missing share, tenth {i + 1} of the call", value=miss[i] / tot[i]) for i in range(10)]
    rows += [dict(item="first labelled second, median", value=np.median(first)),
             dict(item="first labelled second, p90", value=np.percentile(first, 90)),
             dict(item="first labelled second, max", value=max(first)),
             dict(item="missing share between first and last labelled second", value=np.nanmean(inner))]
    rows += [dict(item=f"per-second quality, p{p}", value=v) for p, v in zip((1, 10, 50, 90, 99),
                                                                           np.percentile(q, [1, 10, 50, 90, 99]))]
    rows += [dict(item="onset baseline, median (0.5)", value=o5.baseline.median()),
             dict(item="onset minimum quality, median (0.5)", value=o5.min_quality.median()),
             dict(item="onset minimum quality, p10 (0.5)", value=o5.min_quality.quantile(.1)),
             dict(item="onset second, median (0.5)", value=o5.t.median()),
             dict(item="episode seconds, p90 (0.5)", value=o5.episode_s.quantile(.9)),
             dict(item="onsets per call with onsets, median (0.5)", value=per.median()),
             dict(item="onsets per call with onsets, max (0.5)", value=per.max()),
             dict(item="share of onsets in the top 10% of calls with onsets (0.5)",
                  value=per.iloc[:int(np.ceil(0.1 * len(per)))].sum() / len(o5)),
             dict(item="blocks of 100 call numbers", value=len(blk)),
             dict(item="blocks with >= 1 onset (0.5)", value=int((blk > 0).sum())),
             dict(item="calls per block, median", value=C.groupby(C.number // 100).size().median())]
    R = pd.DataFrame(rows)
    R.to_csv(OUT / "x1_diagnostics.csv", index=False)
    print(R.round(3).to_string(index=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--summary", action="store_true", help="rebuild the summary from x1_calls.csv and x1_onsets.csv")
    ap.add_argument("--diagnose", action="store_true", help="post hoc descriptive diagnostics (needs the cache)")
    a = ap.parse_args()
    if a.sample:
        sample()
    if a.run:
        run()
    elif a.summary:
        summarise()
    if a.diagnose:
        diagnose()


if __name__ == "__main__":
    main()
