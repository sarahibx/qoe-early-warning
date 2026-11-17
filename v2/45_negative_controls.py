"""T3 of docs/FINAL_EXPERIMENTS_PROTOCOL.md: negative controls (IP/UDP, random forest, h = 1, fa10).

(a) shuffled labels: the random forest trained on onset lists permuted across training calls
    (42_score_store.py --shuffle); validation threshold and test scoring with the true labels.
(b) time-shifted labels: the unchanged main model and its fa10 thresholds, scored against onsets (and their
    episodes) moved +30 s; onsets leaving the call are dropped. Secondary: circular +30 s shift within the monitored
    part of the call (seconds >= 10), which keeps every onset. Random alarms (fa10 threshold on validation) are scored
    against the same shifted onsets as the matching chance level.
Pass (pre-registered): the control's share warned >= 3 s lies within the random-alarm 95% CI, or the paired
difference control - random has a CI that includes 0.

Usage (from v2/): python 45_negative_controls.py
Outputs: results/final/t3_negative_controls.csv, t3_negative_controls_meta.json
"""
import time

import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q

APPS = ("meet", "teams")
SHIFT = 30


def shifted(base, ids, mode):
    """Onsets and scoring masks after moving every onset and its episode by +SHIFT s (mode 'drop' or 'circular')."""
    st = Q.PRIMARY.startup
    on, val = {}, {}
    for c in ids:
        d = base[c]
        n = d["n"]
        ep = Q.episode_mask(d["fps"], d["on"], d["en"], d["bases"])
        if mode == "half":                                   # (b3) circular shift by half the monitored length
            L = n - st
            sh = L // 2
            new_on = np.sort(np.array([st + (t - st + sh) % L for t in d["on"]], int))
            ep2 = np.zeros(n, bool)
            idx = np.flatnonzero(ep)
            ep2[st + (idx - st + sh) % L] = True
        elif mode == "drop":
            new_on = np.array([t + SHIFT for t in d["on"] if t + SHIFT < n], int)
            ep2 = np.zeros(n, bool)
            ep2[SHIFT:] = ep[:n - SHIFT] if n > SHIFT else []
        else:
            L = n - st
            new_on = np.sort(np.array([st + (t - st + SHIFT) % L for t in d["on"]], int))
            ep2 = np.zeros(n, bool)
            idx = np.flatnonzero(ep)
            ep2[st + (idx - st + SHIFT) % L] = True
        v = np.ones(n, bool)
        v[:st] = False
        v[np.isnan(d["fps"])] = False
        v[ep2] = False
        on[c], val[c] = new_on, v
    return on, val


def permuted(base, store, draw):
    """(b2) test-time onset permutation: within each test fold, onset lists and episodes move between test calls with
    an onset and the same length (a random cycle, so no call keeps its own unless it is alone; seed 6000 + draw)."""
    rng = np.random.default_rng(6000 + draw)
    st = Q.PRIMARY.startup
    on, val, kept = {}, {}, 0
    for k, fk in store["folds"].items():
        for c in fk["te"]:
            on[c], val[c] = base[c]["on"], base[c]["v"]
        groups = {}
        for c in fk["te"]:
            if len(base[c]["on"]):
                groups.setdefault(base[c]["n"], []).append(c)
        for n, g in sorted(groups.items()):
            if len(g) < 2:
                kept += len(g)
                continue
            order = [g[i] for i in rng.permutation(len(g))]
            for i, c in enumerate(order):
                dnr = base[order[(i + 1) % len(order)]]
                ep = Q.episode_mask(dnr["fps"], dnr["on"], dnr["en"], dnr["bases"])
                v = np.ones(n, bool)
                v[:st] = False
                v[np.isnan(base[c]["fps"])] = False
                v[ep] = False
                on[c], val[c] = dnr["on"], v
    return on, val, kept


def main():
    t0 = time.time()
    rows = []
    for app in APPS:
        base, cids = F.load_base(app)
        ids = sorted(cids)
        W = F.weights(len(ids))
        main_st = [F.load_store(app, "ipudp", r) for r in F.DRAWS]
        shuf_st = [F.load_store(app, "ipudp", r, shuffle=True) for r in F.DRAWS]
        conds = {}
        conds["model"] = [F.parts_for(s, base, "random_forest", 1, "fa10") for s in main_st]
        conds["random"] = [F.parts_for(s, base, "random", 1, "fa10") for s in main_st]
        conds["(a) shuffled labels"] = [F.parts_for(s, base, "random_forest", 1, "fa10") for s in shuf_st]
        pp_m, pp_r, kept = [], [], 0
        for r, s in zip(F.DRAWS, main_st):
            on, val, kp = permuted(base, s, r)
            kept += kp
            pp_m.append(F.parts_for(s, base, "random_forest", 1, "fa10", on, val))
            pp_r.append(F.parts_for(s, base, "random", 1, "fa10", on, val))
        nm = "(b2) test-time onset permutation (post hoc)"
        conds[nm], conds[f"random vs {nm}"] = pp_m, pp_r
        print(f"{app}: (b2) calls keeping their own onsets (alone in their length group), all draws: {kept}")
        for mode in ("drop", "circular", "half"):
            on, val = shifted(base, ids, mode)
            nm = {"drop": "(b) +30 s shift", "circular": "(b) +30 s shift (circular)",
                  "half": "(b3) circular half-length shift (post hoc)"}[mode]
            conds[nm] = [F.parts_for(s, base, "random_forest", 1, "fa10", on, val) for s in main_st]
            conds[f"random vs {nm}"] = [F.parts_for(s, base, "random", 1, "fa10", on, val) for s in main_st]
        R = {k: F.five_draw(v, ids, W) for k, v in conds.items()}
        for k, r in R.items():
            ev = int(sum(p["events"] for p in conds[k][0].values()))
            cwo = int(sum(p["events"] > 0 for p in conds[k][0].values()))
            row = dict(app=app, condition=k, onsets=ev, calls_with_onset=cwo)
            for m in ("share_ge3", "recall", "fa_per_hour"):
                lo, hi = F.ci(r[m][2])
                row.update({m: r[m][0], f"{m}_lo": lo, f"{m}_hi": hi})
            ref = "random" if not k.startswith("(b") else f"random vs {k}"
            if k.startswith(("(a)", "(b")) and ev > 0:
                for other, tag in ((ref, "minus_random"), ("model", "minus_model")):
                    lo, hi = F.ci(r["share_ge3"][2] - R[other]["share_ge3"][2])
                    row.update({f"share_ge3_{tag}": r["share_ge3"][0] - R[other]["share_ge3"][0],
                                f"share_ge3_{tag}_lo": lo, f"share_ge3_{tag}_hi": hi})
                rlo, rhi = F.ci(R[ref]["share_ge3"][2])
                within = rlo <= r["share_ge3"][0] <= rhi
                incl0 = row["share_ge3_minus_random_lo"] <= 0 <= row["share_ge3_minus_random_hi"]
                row["passes"] = bool(within or incl0)
            rows.append(row)
    T = pd.DataFrame(rows)
    T.to_csv(F.OUT / "t3_negative_controls.csv", index=False)
    F.write_meta(F.OUT / "t3_negative_controls_meta.json", "T3", t0,
                 dict(shift_s=SHIFT, shuffle_seeds="3000 + 10 x draw + fold"))
    pd.set_option("display.width", 250)
    k = T.copy()
    for c in [c for c in T.columns if c.startswith("share_ge3") or c.startswith("recall")]:
        k[c] = (100 * k[c]).round(1)
    print(k.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
