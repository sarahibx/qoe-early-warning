"""T6 of docs/FINAL_EXPERIMENTS_PROTOCOL.md: temporal baselines on the primary setting (IP/UDP, h = 1, fa10).

(a) cusum: label-free one-sided CUSUM of the byte-rate drop and the inter-arrival-std rise against a causal robust
    reference (median / 1.4826 MAD of the previous 20 rows, >= 5 rows), k = 0.5, no reset; score = max of the two.
(b) gru: one-layer GRU (hidden 32) over the 32 IP/UDP features of rows s-10..s (+ padding flag), standardised with
    training-fold statistics, class-weighted BCE, Adam 1e-3, batch 256, <= 40 epochs, early stopping on the weighted
    validation-call loss (patience 5, best epoch restored), torch seed 0 per fold, one thread.
Same folds as the main grid (read from the score store of 42_score_store.py); thresholds on validation calls with
the protocol's budget rule; per-call results saved per draw. --combine: five-draw means and paired differences
against the random forest with profile-level CIs (B = 2000).

Usage (from v2/):
  python 48_temporal_baselines.py --app meet --draw 0
  python 48_temporal_baselines.py --combine
Outputs: results/final/t6/<app>_draw<r>.pkl (+ _meta.json); --combine: results/final/t6_temporal_baselines.csv
"""
import argparse
import pickle
import time
from pathlib import Path

import numpy as np
import pandas as pd

import final_common as F
import qoe_common as Q

cv = F.cv
OUT = F.OUT / "t6"
CTX, HID, LR, BATCH, EPOCHS, PATIENCE = 11, 32, 1e-3, 256, 40, 5
REF_WIN, MIN_REF, K_CUSUM = 20, 5, 0.5
RULES = ("fa10", "fa5", "fa20")


def cusum_scores(X, cols):
    out = []
    for name, sign in (("bytes", -1.0), ("iat_std", 1.0)):
        x = X[:, cols.index(name)]
        n = len(x)
        C, c = np.zeros(n), 0.0
        for s in range(n):
            ref = x[max(0, s - REF_WIN):s]
            z = 0.0
            if len(ref) >= MIN_REF:
                m = np.median(ref)
                r = max(1.4826 * np.median(np.abs(ref - m)), 1e-9, 0.05 * abs(m))
                z = sign * (x[s] - m) / r
            c = max(0.0, c + z - K_CUSUM)
            C[s] = c
        out.append(C)
    return np.maximum(out[0], out[1])


def windows(X, mu, sd):
    """Rows x CTX x (features + 1): standardised features of rows s-10..s, zero + padding flag before the start."""
    n, p = X.shape
    Z = (X - mu) / sd
    W = np.zeros((n, CTX, p + 1), np.float32)
    for j in range(CTX):
        lag = CTX - 1 - j
        if lag >= n:
            W[:, j, p] = 1.0
            continue
        W[lag:, j, :p] = Z[:n - lag] if lag else Z
        W[:lag, j, p] = 1.0
    return W


def train_gru(Xtr, ytr, Xva, yva, seed=0):
    import torch
    torch.manual_seed(seed)
    torch.set_num_threads(1)
    np_rng = np.random.default_rng(seed)

    class Net(torch.nn.Module):
        def __init__(self, p):
            super().__init__()
            self.gru = torch.nn.GRU(p, HID, batch_first=True)
            self.lin = torch.nn.Linear(HID, 1)

        def forward(self, x):
            _, h = self.gru(x)
            return self.lin(h[-1]).squeeze(-1)
    net = Net(Xtr.shape[2])
    pw = torch.tensor(float((ytr == 0).sum()) / max(1.0, float((ytr == 1).sum())))
    lossf = torch.nn.BCEWithLogitsLoss(pos_weight=pw)
    opt = torch.optim.Adam(net.parameters(), lr=LR)
    Xt, yt = torch.from_numpy(Xtr), torch.from_numpy(ytr.astype(np.float32))
    Xv, yv = torch.from_numpy(Xva), torch.from_numpy(yva.astype(np.float32))
    best, best_state, bad, hist = np.inf, None, 0, []
    for ep in range(EPOCHS):
        net.train()
        perm = np_rng.permutation(len(Xt))
        for i in range(0, len(perm), BATCH):
            b = perm[i:i + BATCH]
            opt.zero_grad()
            loss = lossf(net(Xt[b]), yt[b])
            loss.backward()
            opt.step()
        net.eval()
        with torch.no_grad():
            vl = float(lossf(net(Xv), yv))
        hist.append(vl)
        if vl < best - 1e-6:
            best, bad = vl, 0
            best_state = {k: v.clone() for k, v in net.state_dict().items()}
        else:
            bad += 1
            if bad >= PATIENCE:
                break
    net.load_state_dict(best_state)
    net.eval()
    return net, dict(epochs_run=len(hist), best_epoch=int(np.argmin(hist)) + 1, val_loss=hist)


def predict(net, Xw):
    import torch
    with torch.no_grad():
        return torch.sigmoid(net(torch.from_numpy(Xw))).numpy()


def run(a):
    t0 = time.time()
    base, _, cids, cols = F.s42.load_app(a.app, "ipudp", F.CACHE)
    assert len(cols) == 32
    st = F.load_store(a.app, "ipudp", a.draw)
    Y = {c: Q.make_targets(base[c]["n"], base[c]["on"], 1, Q.LEAD_MAX_S) for c in cids}
    cus = {c: cusum_scores(base[c]["X"], cols) for c in cids}
    parts = {(m, r): {} for m in ("cusum", "gru") for r in RULES}
    thr_log, train_log = {}, {}
    for k, fk in st["folds"].items():
        te, va, tr = fk["te"], fk["va"], fk["tr"]
        assert sorted(te + va + tr) == sorted(cids)
        Xtr_rows = np.concatenate([base[c]["X"][base[c]["v"]] for c in tr])
        mu, sd = Xtr_rows.mean(0), Xtr_rows.std(0)
        sd[sd == 0] = 1.0
        Wc = {c: windows(base[c]["X"], mu, sd) for c in tr + va + te}
        Xtr = np.concatenate([Wc[c][base[c]["v"]] for c in tr])
        ytr = np.concatenate([Y[c][base[c]["v"]] for c in tr])
        Xva = np.concatenate([Wc[c][base[c]["v"]] for c in va])
        yva = np.concatenate([Y[c][base[c]["v"]] for c in va])
        net, log = train_gru(Xtr, ytr, Xva, yva, seed=0)
        train_log[k] = log
        gsc = {c: predict(net, Wc[c]) for c in va + te}
        for m, sc in (("cusum", cus), ("gru", gsc)):
            vs, vv, vo = [sc[c] for c in va], [base[c]["v"] for c in va], [base[c]["on"] for c in va]
            rows = cv.val_table(vs, vv, vo, 1, cv.cands(vs, vv))
            for r in RULES:
                thr = cv.budget_thr(rows, int(r[2:]))
                thr_log[(m, r, k)] = float(thr)
                for c in te:
                    parts[(m, r)][c] = Q.score_call(Q.alarm_list(sc[c], thr), base[c]["on"], base[c]["v"], 1)
        print(f"  {a.app} draw {a.draw} fold {k + 1}/5: GRU {log['epochs_run']} epochs (best {log['best_epoch']})",
              flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"{a.app}_draw{a.draw}.pkl", "wb") as fh:
        pickle.dump(dict(parts=parts, thr=thr_log, train=train_log), fh)
    import torch
    F.write_meta(OUT / f"{a.app}_draw{a.draw}_meta.json", "T6", t0, dict(
        app=a.app, draw=a.draw, torch=torch.__version__,
        cusum=dict(ref_window=REF_WIN, min_ref=MIN_REF, k=K_CUSUM, features=["bytes (drop)", "iat_std (rise)"]),
        gru=dict(context=CTX, hidden=HID, lr=LR, batch=BATCH, max_epochs=EPOCHS, patience=PATIENCE, seed=0,
                 threads=1), train=train_log))
    print(f"saved {a.app} draw {a.draw} ({time.time() - t0:.0f} s)", flush=True)


def combine(a):
    t0 = time.time()
    rows = []
    for app in ("meet", "teams"):
        base, cids = F.load_base(app)
        ids = sorted(cids)
        W = F.weights(len(ids))
        D = [pickle.load(open(OUT / f"{app}_draw{r}.pkl", "rb"))["parts"] for r in F.DRAWS]
        stores = [F.load_store(app, "ipudp", r) for r in F.DRAWS]
        res = {}
        for r in RULES:
            res[("random_forest", r)] = F.five_draw([F.parts_for(s, base, "random_forest", 1, r) for s in stores], ids, W)
            res[("random", r)] = F.five_draw([F.parts_for(s, base, "random", 1, r) for s in stores], ids, W)
            for m in ("cusum", "gru"):
                res[(m, r)] = F.five_draw([d[(m, r)] for d in D], ids, W)
            for m in ("random_forest", "cusum", "gru", "random"):
                x = res[(m, r)]
                row = dict(app=app, rule=r, method=m)
                for k in ("share_ge3", "recall", "fa_per_hour"):
                    lo, hi = F.ci(x[k][2])
                    row.update({k: x[k][0], f"{k}_lo": lo, f"{k}_hi": hi, f"{k}_min": np.nanmin(x[k][1]),
                                f"{k}_max": np.nanmax(x[k][1])})
                if m in ("cusum", "gru"):
                    for ref in ("random_forest", "random"):
                        for k in ("share_ge3", "recall"):
                            lo, hi = F.ci(x[k][2] - res[(ref, r)][k][2])
                            row.update({f"{k}_minus_{ref}": x[k][0] - res[(ref, r)][k][0],
                                        f"{k}_minus_{ref}_lo": lo, f"{k}_minus_{ref}_hi": hi})
                rows.append(row)
    T = pd.DataFrame(rows)
    T.to_csv(F.OUT / "t6_temporal_baselines.csv", index=False)
    F.write_meta(F.OUT / "t6_temporal_baselines_meta.json", "T6 combine", t0)
    pd.set_option("display.width", 250)
    k = T.copy()
    for c in [c for c in T.columns if c.startswith(("share", "recall"))]:
        k[c] = (100 * k[c]).round(1)
    print(k[k.rule == "fa10"].round(2).to_string(index=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", choices=["meet", "teams"])
    ap.add_argument("--draw", type=int)
    ap.add_argument("--combine", action="store_true")
    a = ap.parse_args()
    combine(a) if a.combine else run(a)


if __name__ == "__main__":
    main()
