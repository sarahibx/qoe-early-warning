"""POST HOC (decided after seeing the T8 example timelines; not pre-registered): how many false alarms of the primary
run are followed by a frame-rate drop that the onset rule does not count?

A false alarm on row s is "followed by an uncounted drop" if, within s + 2 .. s + 11 (the credit window at h = 1),
the received fps is <= 0.6 x the median fps of rows s - 9 .. s for >= 2 consecutive labelled seconds (the onset
rule without its 10 fps baseline floor, startup and episode rules). Reference: the same statistic at every other
monitored, labelled row of the same calls. Five draws (false alarms weight 1/5), call-cluster bootstrap (B = 2000).

Usage (from v2/): python 51_fa_followup.py   -> results/final/t8_fa_followup_posthoc.csv
"""
import time

import numpy as np
import pandas as pd

import final_common as F


def followed(fps, s):
    ref = fps[max(0, s - 9):s + 1]
    ref = ref[~np.isnan(ref)]
    if len(ref) < 5:
        return np.nan
    lvl = 0.6 * np.median(ref)
    w = fps[s + 2:s + 12]
    low = (w <= lvl) & ~np.isnan(w)
    return float(np.any(low[:-1] & low[1:])) if len(w) >= 2 else np.nan


def main():
    t0 = time.time()
    fa = pd.read_csv(F.OUT / "t8_false_alarms.csv")
    rows = []
    for app in ("meet", "teams"):
        base, cids = F.load_base(app)
        ids = sorted(cids)
        idx = {c: i for i, c in enumerate(ids)}
        A = fa[fa.app == app]
        fsum, fcnt, rsum, rcnt = (np.zeros(len(ids)) for _ in range(4))
        fa_rows = set()
        for c, s in zip(A.call_id, A.s):
            v = followed(base[c]["fps"], int(s))
            fa_rows.add((c, int(s)))
            if not np.isnan(v):
                fsum[idx[c]] += v / 5
                fcnt[idx[c]] += 1 / 5
        for c in ids:
            d = base[c]
            for s in np.flatnonzero(d["v"]):
                if (c, int(s)) in fa_rows:
                    continue
                v = followed(d["fps"], int(s))
                if not np.isnan(v):
                    rsum[idx[c]] += v
                    rcnt[idx[c]] += 1
        W = F.weights(len(ids))
        with np.errstate(all="ignore"):
            bf, br = (W @ fsum) / (W @ fcnt), (W @ rsum) / (W @ rcnt)
        r = dict(app=app, false_alarms=fcnt.sum(), fa_followed=fsum.sum() / fcnt.sum(),
                 reference_rows=rcnt.sum(), ref_followed=rsum.sum() / rcnt.sum())
        r["diff"] = r["fa_followed"] - r["ref_followed"]
        for k, b in (("fa_followed", bf), ("ref_followed", br), ("diff", bf - br)):
            r[f"{k}_lo"], r[f"{k}_hi"] = F.ci(b)
        rows.append(r)
    T = pd.DataFrame(rows)
    T.to_csv(F.OUT / "t8_fa_followup_posthoc.csv", index=False)
    F.write_meta(F.OUT / "t8_fa_followup_posthoc_meta.json", "T8 post hoc", t0, dict(post_hoc=True))
    print(T.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
