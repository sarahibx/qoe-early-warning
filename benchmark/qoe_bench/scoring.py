"""The benchmark task: onsets, scored-second mask, alarm policy, one-to-one matching and the validation-threshold rule.

A standalone copy of the corresponding functions of v2/qoe_common.py, v2/05_cv_eval.py and v2/54_low_budget.py
(numpy only). tests/test_equivalence.py checks it against v2 on every in-lab call.
"""
import numpy as np

# ---- task constants (TASK.md)
LABEL_SHIFT = 1          # the label second t describes frames received in second t + 1 of the capture grid
STARTUP_S = 10           # seconds ignored at call start (no onset, no alarm)
DROP = 0.40              # onset: fps <= (1 - DROP) x baseline ...
PERSIST_S = 2            # ... for at least this many consecutive seconds
BASE_WIN, BASE_MIN = 10, 5   # baseline = median of the last BASE_WIN non-degraded labelled seconds (>= BASE_MIN)
MIN_BASE_FPS = 10.0      # no onset while the baseline is below this
RECOVER_FRAC = 0.8       # an episode lasts until fps > RECOVER_FRAC x the onset baseline
WMAX = 10                # credit window: s + h + 1 <= t <= s + WMAX + 1
COOLDOWN_S = 5           # no new alarm within this many seconds after an alarm
PROCESSING_S = 0.083     # delivered warning = t - s - 1 - PROCESSING_S
BUDGETS = (2, 5, 10, 20)
HORIZONS = (1, 3, 5)


def shift_labels(fps, s=LABEL_SHIFT):
    fps = np.asarray(fps, float)
    if s <= 0:
        return fps.copy()
    return np.concatenate([fps[s:], np.full(s, np.nan)])


def onsets_of(fps):
    """(onsets, ends, baselines) of a shifted fps label series."""
    n = len(fps)
    deg = np.zeros(n, bool)
    bases = np.full(n, np.nan)
    stable = []
    for t in range(STARTUP_S, n):
        x = fps[t]
        if np.isnan(x):
            continue
        base = np.median(stable[-BASE_WIN:]) if len(stable) >= BASE_MIN else np.nan
        bases[t] = base
        flag = False if (np.isnan(base) or base < MIN_BASE_FPS) else x <= (1.0 - DROP) * base
        deg[t] = flag
        if not flag:
            stable.append(x)
    on, en, t = [], [], 0
    while t < n:
        if deg[t]:
            u = t
            while u + 1 < n and deg[u + 1]:
                u += 1
            if u - t + 1 >= PERSIST_S:
                on.append(t)
                en.append(u)
            t = u + 1
        else:
            t += 1
    return np.array(on, int), np.array(en, int), bases


def scored_mask(fps, on, en, bases):
    """Seconds whose unmatched alarms count as false: after the startup, labelled, outside every episode."""
    n = len(fps)
    v = np.ones(n, bool)
    v[:STARTUP_S] = False
    v[np.isnan(fps)] = False
    for a, b in zip(on, en):
        u, thr = b, RECOVER_FRAC * bases[a]
        while u + 1 < n and not np.isnan(fps[u + 1]) and fps[u + 1] <= thr:
            u += 1
        v[a:u + 1] = False
    return v


def call_truth(fps):
    """Everything the scorer needs for one call, from its aligned label (labels_<app>.csv: already shifted, so row s
    holds the frames received in the second after row s's packets; shift_labels documents the shift)."""
    fps = np.asarray(fps, float)
    on, en, bases = onsets_of(fps)
    return dict(n=len(fps), on=on, v=scored_mask(fps, on, en, bases))


def alarms(score, thr):
    """Alarm seconds: score >= thr after the startup, then the cooldown. Uses no label."""
    score = np.asarray(score, float)
    out, last = [], -10 ** 9
    for s in np.flatnonzero(score >= thr):
        if s >= STARTUP_S and s - last > COOLDOWN_S:
            out.append(s)
            last = s
    return np.array(out, int)


def window(t, h):
    return t - WMAX - 1, t - h - 1


def score_call(fired, on, v, h):
    """One-to-one matching (onsets in time order, each takes the earliest unused alarm in its window). Unmatched
    alarms in a masked second are 'during degradation'; the rest are false alarms."""
    fired = np.asarray(fired, int)
    used = np.zeros(len(fired), bool)
    leads = []
    for t in np.sort(np.asarray(on, int)):
        lo, hi = window(int(t), h)
        ok = np.flatnonzero(~used & (fired >= lo) & (fired <= hi))
        if len(ok):
            used[ok[0]] = True
            leads.append(int(t - fired[ok[0]]))
    masked = ~v[fired] if len(fired) else np.zeros(0, bool)
    dw = [x - 1 - PROCESSING_S for x in leads]
    return dict(events=len(on), warned=len(leads), alarms=len(fired), false_alarms=int(np.sum(~used & ~masked)),
                hours=float(v.sum()) / 3600.0, warned_dw3=sum(d >= 3 for d in dw), delivered_warning_s=dw)


def _agg(parts):
    ev = sum(p["events"] for p in parts)
    fa = sum(p["false_alarms"] for p in parts)
    hr = sum(p["hours"] for p in parts)
    return (fa / hr if hr else np.nan), (sum(p["warned"] for p in parts) / ev if ev else 0.0)


def _val_rows(scores, truths, h, thrs):
    rows = []
    for t in thrs:
        fa, rec = _agg([score_call(alarms(s, t), d["on"], d["v"], h) for s, d in zip(scores, truths)])
        rows.append((t, fa, 0.0 if np.isnan(rec) else rec))
    return rows


def threshold(scores, truths, h, budget):
    """Validation-threshold rule (R1): the largest validation recall with FA/h <= budget on the protocol grid
    (quantiles 0.5-0.99 and 0.991-0.9995 of the scored-second scores), ties to the lower FA/h; if none, the same
    over every distinct score above the 99th percentile; if still none, None (no alarm in that test fold)."""
    allv = np.concatenate([np.asarray(s, float)[d["v"]] for s, d in zip(scores, truths)])
    if len(allv) == 0:
        return None
    q = np.concatenate([np.linspace(0.5, 0.99, 50), np.linspace(0.991, 0.9995, 20)])
    for grid in (np.unique(np.quantile(allv, q)), np.unique(allv[allv > np.quantile(allv, 0.99)])):
        ok = [r for r in _val_rows(scores, truths, h, grid) if not np.isnan(r[1]) and r[1] <= budget]
        if ok:
            return float(max(ok, key=lambda r: (r[2], -r[1]))[0])
    return None
