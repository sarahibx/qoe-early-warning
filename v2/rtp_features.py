"""RTP features for the --setting rtp path (protocol v2). No model is trained or evaluated on them yet.

Packets: exactly the downlink packets of the IP/UDP setting (qoe_common.load_packets(hashed_client=True), down =
dst is the client and src is not; arrival order = capture time, ties in capture order); bytes = the same `length`
column (udp.length). Only packets with a VALID RTP header are used (the task-2 rule of 23_rtp_coverage.py): the
SSRC has >= MIN_PKTS packets and >= MIN_STEP1 of its consecutive sequence steps (arrival order, 16-bit unwrapped)
are exactly +1.

Stream selection is CAUSAL (task 6): at row s the valid SSRCs, the video payload type (largest mean packet size
among the valid SSRCs' packets) and the video SSRCs (valid SSRCs with a packet of the video payload type) are
decided from the packets that arrived by the end of row s, with the same rules. Before any SSRC is valid the row
has no video stream (every RTP feature 0, rtp_no_video = 1). The whole-call choice (select_streams) is kept for the eligibility
rule (a study-inclusion decision, not seen by the predictor) and for the agreement report.
Eligible call: >= ELIGIBLE_BYTE_SHARE of the kept downlink bytes after the startup (label grid seconds >= 10) are
valid RTP (whole call), and at least one valid SSRC carries the video payload type.

Every (SSRC, payload type) stream keeps its own state over its whole history (only packets that arrived so far);
the row's selection decides which streams are summed. Per row s (packets arriving in [t0+s, t0+s+1)):
  rtp_frames                 distinct RTP timestamps of the video streams whose first marker-bit packet arrived
                             in the second
  rtp_frame_bytes_mean/_max  bytes of each completed frame: packets of that (SSRC, timestamp) that arrived by the
                             end of the row, duplicates excluded; mean and max over the frames completed in it
  rtp_frame_gap_media_s      mean over the frames completed in the second of the gap to the previous completed
                             frame of the same stream in media time: RTP timestamp difference (32-bit unwrapped)
                             / 90000
  rtp_frame_gap_arrival_s    the same gaps in arrival time (marker-packet arrival times)
  rtp_frame_gap_ratio        rtp_frame_gap_arrival_s / rtp_frame_gap_media_s
  rtp_lost                   sequence numbers declared lost: a missing number is due when a later number arrives;
                             it is lost once it is more than LOSS_OVERDUE_S overdue and still missing, counted once,
                             in the row in which it becomes overdue
  rtp_out_of_order           arrivals of a number below the highest seen so far, not received before
  rtp_duplicates             arrivals of a number already received
  rtp_restarts               sequence discontinuities of two kinds, both of which reset that SSRC's sequence state
                             (the jump is not counted as loss, and gaps still pending are dropped): RFC 3550 restarts
                             (A.1 MAX_DROPOUT / MAX_MISORDER: a forward jump > 3000 or a backward jump > 100), and
                             the rate rule (task 7): a forward jump > 100 that exceeds 2 x the SSRC's packet rate
                             over the 5 s before the gap x the arrival gap at the jump
  rtp_other_pt_pkts/_bytes   packets / bytes per second of valid SSRCs on payload types other than the video one
                             (NOT called retransmissions: the payload type mapping is not known from the capture)
  rtp_jitter_rfc3550_ms      RFC 3550 interarrival jitter (A.8: D = (R_i - R_j) - (S_i - S_j) with arrival R in
                             90 kHz units, J += (|D| - J) / 16, every packet in arrival order) per video stream;
                             the last value in the second of each stream with a packet in it, max across streams,
                             in ms (/ 90)
  rtp_no_video               1 if the row has no video stream yet (causal selection), else 0; in such rows every
                             RTP feature above is 0 (task 7)
Undefined values (no completed frame, no gap, no video packet in the second) are NaN in rtp_second_features; the
context transforms skip them and the model matrix fills the rest with 0 (rtp_context).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MIN_PKTS, MIN_STEP1 = 50, 0.90          # valid SSRC (task 2 rule, 23_rtp_coverage.py)
ELIGIBLE_BYTE_SHARE = 0.90
STARTUP_S = 10
RTP_CLOCK = 90000
LOSS_OVERDUE_S = 0.200
MAX_DROPOUT, MAX_MISORDER = 3000, 100   # RFC 3550 A.1
JUMP_MIN_STEP, JUMP_RATE_FACTOR, JUMP_RATE_WINDOW_S = 100, 2.0, 5.0   # rate-based discontinuity rule (task 7)
RTP_BASE =["rtp_frames", "rtp_frame_bytes_mean", "rtp_frame_bytes_max", "rtp_frame_gap_media_s",
            "rtp_frame_gap_arrival_s", "rtp_frame_gap_ratio", "rtp_lost", "rtp_out_of_order", "rtp_duplicates",
            "rtp_restarts", "rtp_other_pt_pkts", "rtp_other_pt_bytes", "rtp_jitter_rfc3550_ms"]
RTP_FLAGS = ["rtp_no_video"]            # indicator columns: no context transforms
COUNTS = {"rtp_frames", "rtp_lost", "rtp_out_of_order", "rtp_duplicates", "rtp_restarts", "rtp_other_pt_pkts",
          "rtp_other_pt_bytes"}
NO_PT = -1                               # payload-type key for packets without a parsed payload type


# ------------------------------------------------------------------ parsing and stream selection
def first_value(x: pd.Series) -> pd.Series:
    """tshark writes repeated fields comma-separated; keep the first (as 23_rtp_coverage.first)."""
    s = x.astype(str).str.split(",").str[0].str.strip()
    return s.where(~s.isin(["nan", "", "None"]))


def downlink_rtp(pk: pd.DataFrame) -> pd.DataFrame:
    """The IP/UDP setting's downlink packets (arrival order kept) with parsed RTP fields: ssrc (str), seq, ts, pt,
    marker (numeric, NaN if absent)."""
    dn = pk[pk["down"].astype(bool)].copy()
    dn["ssrc"] = first_value(dn["rtp_ssrc"]) if "rtp_ssrc" in dn else np.nan
    for c, src in (("seq", "rtp_seq"), ("ts", "rtp_ts"), ("pt", "rtp_pt"), ("marker", "rtp_marker")):
        dn[c] = pd.to_numeric(first_value(dn[src]), errors="coerce") if src in dn else np.nan
    return dn


def _step1(seq: np.ndarray) -> np.ndarray:
    """1 where a packet's sequence number is exactly +1 (16-bit) from the previous packet with a number."""
    q = np.asarray(seq, np.int64)
    return (((np.diff(q) + 32768) % 65536) - 32768) == 1 if len(q) > 1 else np.zeros(0, bool)


def select_streams(dn: pd.DataFrame) -> dict:
    """Whole-call choice: valid SSRCs (task-2 rule), the video payload type and the video SSRCs."""
    valid, rows = [], []
    for ss, g in dn.dropna(subset=["ssrc"]).groupby("ssrc", sort=True):
        st = _step1(g["seq"].dropna().to_numpy(np.int64))
        frac1 = float(np.mean(st)) if len(st) else 0.0
        ok = len(g) >= MIN_PKTS and frac1 >= MIN_STEP1
        rows.append(dict(ssrc=ss, pkts=len(g), frac_step1=frac1, valid=ok))
        if ok:
            valid.append(ss)
    V = dn[dn["ssrc"].isin(valid)]
    video_pt = None
    if len(V) and V["pt"].notna().any():
        video_pt = int(V.groupby("pt")["length"].mean().idxmax())
    video_ssrcs = sorted(V.loc[V["pt"] == video_pt, "ssrc"].unique()) if video_pt is not None else []
    return dict(valid_ssrcs=valid, video_pt=video_pt, video_ssrcs=video_ssrcs, ssrc_table=rows)


def causal_selection(dn: pd.DataFrame, t0: float, n: int) -> list[dict]:
    """The same rules as select_streams, decided at the end of every row s from the packets that arrived by
    t0+s+1. Returns per row dict(valid=frozenset, video_pt=int|None, video=frozenset)."""
    end = t0 + np.arange(n, dtype=float) + 1.0
    d = dn.dropna(subset=["ssrc"])
    ssrcs = sorted(d["ssrc"].unique())
    cnt, frac = {}, {}
    for ss in ssrcs:
        g = d[d["ssrc"] == ss]
        t = g["time"].to_numpy(float)
        cnt[ss] = np.searchsorted(t, end, side="left")                    # packets with time < end
        gq = g.dropna(subset=["seq"])
        tq = gq["time"].to_numpy(float)
        st = _step1(gq["seq"].to_numpy(np.int64))
        steps = np.searchsorted(tq[1:], end, side="left") if len(tq) > 1 else np.zeros(n, int)
        good = np.concatenate([[0], np.cumsum(st)])[steps] if len(tq) > 1 else np.zeros(n)
        with np.errstate(all="ignore"):
            frac[ss] = np.where(steps > 0, good / np.maximum(steps, 1), 0.0)
    # cumulative bytes / packets per (ssrc, pt) for the video payload type
    dp = d.dropna(subset=["pt"])
    keys = sorted({(s, int(p)) for s, p in zip(dp["ssrc"], dp["pt"])})
    cum = {}
    for s, p in keys:
        g = dp[(dp["ssrc"] == s) & (dp["pt"] == p)]
        t = g["time"].to_numpy(float)
        k = np.searchsorted(t, end, side="left")
        cs = np.concatenate([[0.0], np.cumsum(g["length"].to_numpy(float))])
        cum[(s, p)] = (k, cs[k])
    out = []
    for r in range(n):
        valid = frozenset(ss for ss in ssrcs if cnt[ss][r] >= MIN_PKTS and frac[ss][r] >= MIN_STEP1)
        tot = {}
        for (s, p), (k, b) in cum.items():
            if s in valid and k[r] > 0:
                c0, b0 = tot.get(p, (0, 0.0))
                tot[p] = (c0 + k[r], b0 + b[r])
        vpt = None
        if tot:
            pts = sorted(tot)
            means = [tot[p][1] / tot[p][0] for p in pts]
            vpt = pts[int(np.argmax(means))]                               # first max, as idxmax
        video = frozenset(s for (s, p), (k, _) in cum.items() if p == vpt and s in valid and k[r] > 0)
        out.append(dict(valid=valid, video_pt=vpt, video=video))
    return out


def eligibility(dn: pd.DataFrame, sel: dict, t0: float, n: int, startup: int = STARTUP_S) -> dict:
    """>= ELIGIBLE_BYTE_SHARE of kept downlink bytes after startup are valid RTP, and a video SSRC exists (whole
    call: a study-inclusion rule)."""
    after = dn[(dn["time"] >= t0 + startup) & (dn["time"] < t0 + n)]
    tot = float(after["length"].sum())
    share = float(after.loc[after["ssrc"].isin(sel["valid_ssrcs"]), "length"].sum() / tot) if tot > 0 else np.nan
    reasons = []
    if n <= startup:
        reasons.append(f"label grid of {n} s has no second after the {startup} s startup")
    elif not (share >= ELIGIBLE_BYTE_SHARE):
        reasons.append(f"valid-RTP byte share after startup {share:.3f} < {ELIGIBLE_BYTE_SHARE}")
    if not sel["video_ssrcs"]:
        reasons.append("no valid SSRC carries the video payload type")
    return dict(rtp_byte_share_after_startup=share, rtp_eligible=not reasons, rtp_exclusion="; ".join(reasons),
                rtp_valid_ssrcs=len(sel["valid_ssrcs"]), rtp_video_ssrcs=len(sel["video_ssrcs"]),
                rtp_video_pt=sel["video_pt"])


# ------------------------------------------------------------------ per-stream building blocks
def unwrap(x: np.ndarray, bits: int) -> np.ndarray:
    """Unwrap a modular counter in arrival order: each value is placed nearest to the previous unwrapped one."""
    x = np.asarray(x, np.int64)
    if len(x) == 0:
        return x
    m, half = 1 << bits, 1 << (bits - 1)
    d = ((np.diff(x) + half) % m) - half
    return np.concatenate([[x[0]], x[0] + np.cumsum(d)])


def seq_events(seq: np.ndarray, t: np.ndarray, overdue: float = LOSS_OVERDUE_S,
               max_dropout: int = MAX_DROPOUT, max_misorder: int = MAX_MISORDER) -> dict:
    """One SSRC, packets in arrival order (16-bit seq, arrival times t). Returns times of loss declarations,
    out-of-order arrivals, duplicate arrivals, restarts (both kinds below) and rate-rule discontinuities alone, a
    per-packet duplicate mask, and one record per forward jump > JUMP_MIN_STEP that is not an RFC restart.

    The step of each arrival is taken against the highest number of the current epoch, as the nearest 16-bit
    difference d. d > max_dropout or d < -max_misorder is a restart (RFC 3550 A.1). Otherwise a forward jump
    d > JUMP_MIN_STEP is a discontinuity when d > JUMP_RATE_FACTOR x rate x gap: gap = t_i - t_{i-1}, the arrival
    time since the SSRC's previous packet; rate = the SSRC's packets in the JUMP_RATE_WINDOW_S seconds before the gap
    ([t_{i-1} - 5, t_{i-1}]) / JUMP_RATE_WINDOW_S (a window ending at t_i would overlap the gap itself and read 0
    after any outage >= 5 s). So: more numbers skipped than the stream could have sent in the gap. Both
    start a new epoch at that packet: no loss is counted for the jump, and gaps of the old epoch not yet overdue
    are dropped. Within an epoch: a number is due when a higher one arrives; it is declared lost at due + overdue
    unless it arrived by then (arrival exactly at due + overdue is in time) and before the epoch ended; each at
    most once."""
    seq = np.asarray(seq, np.int64)
    t = np.asarray(t, float)
    lost_t, ooo_t, dup_t, rst_t, disc_t, jumps = [], [], [], [], [], []
    dup = np.zeros(len(seq), bool)
    if len(seq) == 0:
        return dict(lost=np.zeros(0), ooo=np.zeros(0), dup=np.zeros(0), restarts=np.zeros(0), discont=np.zeros(0),
                    dup_mask=dup, jumps=jumps)
    ext = np.empty(len(seq), np.int64)
    epoch = np.zeros(len(seq), np.int64)
    # packets of the SSRC in the 5 s before the gap of packet i: arrivals in [t[i-1] - 5, t[i-1]] (packet i-1 included)
    in_window = np.zeros(len(t), np.int64)
    in_window[1:] = np.arange(1, len(t)) - np.searchsorted(t, t[:-1] - JUMP_RATE_WINDOW_S, side="left")
    hi, ep = int(seq[0]), 0
    ext[0] = hi
    for i in range(1, len(seq)):
        dlt = ((int(seq[i]) - hi + 32768) % 65536) - 32768
        new_epoch = dlt > max_dropout or dlt < -max_misorder
        if not new_epoch and dlt > JUMP_MIN_STEP:
            rate = in_window[i] / JUMP_RATE_WINDOW_S
            gap = t[i] - t[i - 1]
            could = rate * gap
            new_epoch = dlt > JUMP_RATE_FACTOR * could
            jumps.append(dict(time=t[i], step=dlt, gap_s=gap, rate_pps=rate, could_send=could,
                              discontinuity=bool(new_epoch)))
            if new_epoch:
                disc_t.append(t[i])
        if new_epoch:
            ep += 1
            rst_t.append(t[i])
            hi = int(seq[i])
            ext[i] = hi
        else:
            ext[i] = hi + dlt
            hi = max(hi, int(ext[i]))
        epoch[i] = ep
    ep_end = {}                                               # epoch -> time its successor starts
    for i in range(1, len(seq)):
        if epoch[i] != epoch[i - 1]:
            ep_end[int(epoch[i - 1])] = t[i]
    first_arr = {}
    for i in range(len(seq)):
        k = (int(epoch[i]), int(ext[i]))
        if k in first_arr:
            dup[i] = True
            dup_t.append(t[i])
        else:
            first_arr[k] = t[i]
    hi = None                                                 # (epoch, highest number) seen so far
    for i in range(len(seq)):
        if dup[i]:
            continue
        e, ep = int(ext[i]), int(epoch[i])
        if hi is None or hi[0] != ep:                         # first packet of the call or of a new epoch
            hi = (ep, e)
            continue
        if e < hi[1]:
            ooo_t.append(t[i])
        elif e > hi[1]:
            due = t[i] + overdue
            stop = ep_end.get(ep, np.inf)
            if due < stop:
                for m in range(hi[1] + 1, e):                 # numbers skipped by this arrival
                    a = first_arr.get((ep, m))
                    if a is None or a > due:
                        lost_t.append(due)
            hi = (ep, e)
    return dict(lost=np.array(lost_t), ooo=np.array(ooo_t), dup=np.array(dup_t), restarts=np.array(rst_t),
                discont=np.array(disc_t), dup_mask=dup, jumps=jumps)


def rfc3550_jitter(t: np.ndarray, ts: np.ndarray, clock: int = RTP_CLOCK) -> np.ndarray:
    """RFC 3550 A.8 interarrival jitter after each packet (RTP timestamp units), packets in arrival order:
    D = (R_i - R_{i-1}) - (S_i - S_{i-1}), R = arrival time in timestamp units, J += (|D| - J) / 16; J = 0 at the
    first packet."""
    R = np.asarray(t, float) * clock
    S = unwrap(np.asarray(ts, np.int64), 32).astype(float)
    J = np.zeros(len(R))
    j = 0.0
    for i in range(1, len(R)):
        d = (R[i] - R[i - 1]) - (S[i] - S[i - 1])
        j += (abs(d) - j) / 16.0
        J[i] = j
    return J


# ------------------------------------------------------------------ per-second features
def _bin(times, t0, n):
    s = np.floor(np.asarray(times, float) - t0).astype(np.int64)
    ok = (s >= 0) & (s < n)
    return s, ok


def _count(times, t0, n, w=None):
    s, ok = _bin(times, t0, n)
    w = None if w is None else np.asarray(w, float)[ok]
    return np.bincount(s[ok], weights=w, minlength=n).astype(float)[:n]


def ssrc_seq_rows(g: pd.DataFrame, t0: float, n: int):
    """Sequence events of one SSRC over ALL its packets (any payload type share one sequence space), arrival
    order: per-row counts of lost / out-of-order / duplicates / restarts, and the duplicate flag per packet."""
    q = g.dropna(subset=["seq"])
    ev = seq_events(q["seq"].to_numpy(np.int64), q["time"].to_numpy(float))
    rows = {c: _count(ev[c], t0, n) for c in ("lost", "ooo", "dup", "restarts")}
    return rows, pd.Series(ev["dup_mask"], index=q.index)


def stream_rows(g: pd.DataFrame, t0: float, n: int, dup: pd.Series | None = None) -> dict:
    """Per-row media contributions of one (SSRC, payload type) stream; g = its packets in arrival order: packets,
    bytes, RFC 3550 jitter (last value per row) and completed frames (bytes, media gap, arrival gap). `dup` = the
    SSRC-level duplicate flags (ssrc_seq_rows); duplicates are left out of frame bytes and frame completion. State
    (jitter, previous frame) runs over the stream's whole history; every row uses packets that arrived by its end."""
    out = dict(pkts=_count(g["time"], t0, n), bytes=_count(g["time"], t0, n, g["length"]),
               jit=np.full(n, np.nan), frames={})
    q = g.dropna(subset=["seq", "ts"])
    if not len(q):
        return out
    t = q["time"].to_numpy(float)
    J = rfc3550_jitter(t, q["ts"].to_numpy(np.int64))
    sj, okj = _bin(t, t0, n)
    out["jit"][sj[okj]] = J[okj]                              # arrival order: the last write per row wins
    ts_u = unwrap(q["ts"].to_numpy(np.int64), 32)
    L = q["length"].to_numpy(float)
    if dup is None:
        dup = ssrc_seq_rows(q, t0, n)[1]
    keep = ~dup.reindex(q.index, fill_value=False).to_numpy(bool)
    mk = q["marker"].to_numpy(float) == 1
    by_ts = {}
    for i in np.flatnonzero(keep):
        by_ts.setdefault(int(ts_u[i]), ([], []))
        by_ts[int(ts_u[i])][0].append(t[i])
        by_ts[int(ts_u[i])][1].append(L[i])
    end = t0 + np.arange(n, dtype=float) + 1.0
    prev_ts, prev_t, seen = None, None, set()
    for i in np.flatnonzero(mk & keep):
        if ts_u[i] in seen:
            continue
        seen.add(ts_u[i])
        row = int(np.floor(t[i] - t0))
        if 0 <= row < n:
            ta, la = by_ts[int(ts_u[i])]
            b = float(np.sum(np.asarray(la)[np.asarray(ta) < end[row]]))
            gm = (ts_u[i] - prev_ts) / RTP_CLOCK if prev_ts is not None else np.nan
            ga = t[i] - prev_t if prev_t is not None else np.nan
            out["frames"].setdefault(row, []).append((b, gm, ga))
        prev_ts, prev_t = ts_u[i], t[i]
    return out


def rtp_second_features(dn: pd.DataFrame, t0: float, n: int, sel: dict | None = None,
                        selection: list[dict] | None = None) -> pd.DataFrame:
    """RTP features per row (NaN where undefined). `dn` = downlink_rtp(pk). Stream selection: causal per row
    (causal_selection, the default); a whole-call `sel` (select_streams) fixes it for every row instead."""
    if selection is None:
        if sel is None:
            selection = causal_selection(dn, t0, n)
        else:
            fixed = dict(valid=frozenset(sel["valid_ssrcs"]), video_pt=sel["video_pt"], video=frozenset(sel["video_ssrcs"]))
            selection = [fixed] * n
    d = dn.dropna(subset=["ssrc"])
    pt_key = d["pt"].fillna(NO_PT).astype(int)
    streams = {}
    for (s, p), g in d.groupby([d["ssrc"], pt_key], sort=True):
        streams[(s, int(p))] = g
    need_video = {(s, p) for row in selection for s in row["video"] for p in [row["video_pt"]] if p is not None}
    seq_rows, dups = {}, {}
    for s in {s for s, _ in need_video}:                      # sequence state per SSRC, all payload types
        seq_rows[s], dups[s] = ssrc_seq_rows(d[d["ssrc"] == s], t0, n)
    rows = {k: (stream_rows(g, t0, n, dups[k[0]]) if k in need_video else
                dict(pkts=_count(g["time"], t0, n), bytes=_count(g["time"], t0, n, g["length"])))
            for k, g in streams.items()}
    F = pd.DataFrame(index=pd.RangeIndex(n), columns=RTP_BASE, dtype=float)
    for c in COUNTS:
        F[c] = 0.0
    vals = {c: np.full(n, np.nan) for c in RTP_BASE if c not in COUNTS}
    cnt = {c: np.zeros(n) for c in COUNTS}
    for r, sr in enumerate(selection):
        vk = [(s, sr["video_pt"]) for s in sorted(sr["video"]) if (s, sr["video_pt"]) in rows]   # fixed order
        ok = [k for k in rows if k[0] in sr["valid"] and k[1] != sr["video_pt"]]
        cnt["rtp_other_pt_pkts"][r] = sum(rows[k]["pkts"][r] for k in ok)
        cnt["rtp_other_pt_bytes"][r] = sum(rows[k]["bytes"][r] for k in ok)
        fr, jit = [], []
        for k in vk:
            x, sq = rows[k], seq_rows[k[0]]
            for c, src in (("rtp_lost", "lost"), ("rtp_out_of_order", "ooo"), ("rtp_duplicates", "dup"),
                           ("rtp_restarts", "restarts")):
                cnt[c][r] += sq[src][r]
            fr += x["frames"].get(r, [])
            if np.isfinite(x["jit"][r]):
                jit.append(x["jit"][r])
        cnt["rtp_frames"][r] = len(fr)
        if fr:
            b = np.array([f[0] for f in fr])
            gm = np.array([f[1] for f in fr], float)
            ga = np.array([f[2] for f in fr], float)
            vals["rtp_frame_bytes_mean"][r], vals["rtp_frame_bytes_max"][r] = b.mean(), b.max()
            if np.isfinite(gm).any():
                vals["rtp_frame_gap_media_s"][r] = np.nanmean(gm)
            if np.isfinite(ga).any():
                vals["rtp_frame_gap_arrival_s"][r] = np.nanmean(ga)
        if jit:
            vals["rtp_jitter_rfc3550_ms"][r] = max(jit) / (RTP_CLOCK / 1000.0)
    for c in COUNTS:
        F[c] = cnt[c]
    for c, v in vals.items():
        F[c] = v
    m = F["rtp_frame_gap_media_s"]
    F["rtp_frame_gap_ratio"] = (F["rtp_frame_gap_arrival_s"] / m).where(m > 0)
    no_video = np.array([sr["video_pt"] is None for sr in selection], bool)
    F.loc[no_video, RTP_BASE] = 0.0                           # no video stream yet: 0, flagged in rtp_no_video
    F["rtp_no_video"] = no_video.astype(float)
    return F.astype(float)


def selection_agreement(selection: list[dict], sel: dict, startup: int = STARTUP_S) -> dict:
    """Rows after startup where the causal choice equals the whole-call one: the video stream (video payload type
    and video SSRC set) and, stricter, also the valid SSRC set."""
    rows = selection[startup:]
    vid = frozenset(sel["video_ssrcs"])
    val = frozenset(sel["valid_ssrcs"])
    same_video = sum(r["video_pt"] == sel["video_pt"] and r["video"] == vid for r in rows)
    same_all = sum(r["video_pt"] == sel["video_pt"] and r["video"] == vid and r["valid"] == val for r in rows)
    return dict(rtp_sel_rows=len(rows), rtp_sel_same_video=int(same_video), rtp_sel_same_all=int(same_all),
                rtp_sel_no_video=int(sum(r["video_pt"] is None for r in rows)))


def rtp_context(R: pd.DataFrame) -> pd.DataFrame:
    """The 3 s and 5 s context transforms of qoe_common.add_context (m3, m5, std5, slope5) on every RTP base
    feature, computed on the raw series (NaN skipped); remaining NaN -> 0 in the model matrix."""
    import warnings
    out = R.copy()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        for c in RTP_BASE:
            s = R[c]
            out[f"{c}_m3"] = s.rolling(3, min_periods=1).mean()
            out[f"{c}_m5"] = s.rolling(5, min_periods=1).mean()
            out[f"{c}_std5"] = s.rolling(5, min_periods=2).std()
            out[f"{c}_slope5"] = (s - s.shift(4)) / 4.0
    return out.replace([np.inf, -np.inf], 0.0).fillna(0.0)


def rtp_block(pk: pd.DataFrame, t0: float, n: int):
    """Everything the rtp setting adds for one call: (feature matrix with context, raw features, info). Features
    use the causal stream selection; eligibility and the agreement report use the whole-call one."""
    dn = downlink_rtp(pk)
    sel = select_streams(dn)
    info = eligibility(dn, sel, t0, n)
    selection = causal_selection(dn, t0, n)
    R = rtp_second_features(dn, t0, n, selection=selection)
    info.update(selection_agreement(selection, sel))
    info.update(rtp_valid_ssrc_ids=list(sel["valid_ssrcs"]), rtp_video_ssrc_ids=list(sel["video_ssrcs"]))
    return rtp_context(R), R, info
