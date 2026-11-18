"""Per-second WebRTC receiver statistics on the label grid (Round 3, S1 and S2 of docs/FINAL_EXPERIMENTS_PROTOCOL.md).

Source: the inbound video track that the label uses (qoe_common.label_track). Every statistic is a webrtc-internals
series sampled with the frame counter framesReceived; sample k gets its real time from qoe_common.sample_times (the
label's own timing) and values are averaged within a 1 s grid second (qoe_common.place_rate_on_grid), so the grid is
the label's grid: same start, same length. Series that start later than the frame counter (qpSum, frameWidth,
frameHeight) share its end time and are aligned on their last samples.

Columns (NaN where undefined):
  rates (increment / real sample spacing; a counter decrease is missing):
    rx_packets, rx_packets_lost, rx_bitrate (bit/s), rx_frames_dropped, rx_keyframes, rx_nack, rx_pli, rx_fir,
    rx_freezes, rx_freeze_s (freeze seconds per second), rx_pauses, rx_pause_s
  per-frame interval values (increment of the numerator / increment of the frame count; none if no frame):
    rx_jb_delay_ms (jitterBufferDelay / jitterBufferEmittedCount), rx_decode_ms, rx_processing_ms, rx_ifd_mean_ms,
    rx_ifd_std_ms (from totalSquaredInterFrameDelay), rx_qp (qpSum / framesDecoded), rx_frame_bytes
    (bytesReceived / framesReceived)
  current values: rx_jitter_ms, rx_frame_width, rx_frame_height
  frame counters (not used by the S1 statistics model): rx_fps_received, rx_fps_decoded
"""
from pathlib import Path

import numpy as np
import pandas as pd

import qoe_common as Q

RATES = {"rx_packets": ("packetsReceived", 1.0), "rx_packets_lost": ("packetsLost", 1.0),
         "rx_bitrate": ("bytesReceived", 8.0), "rx_frames_dropped": ("framesDropped", 1.0),
         "rx_keyframes": ("keyFramesDecoded", 1.0), "rx_nack": ("nackCount", 1.0), "rx_pli": ("pliCount", 1.0),
         "rx_fir": ("firCount", 1.0), "rx_freezes": ("freezeCount", 1.0), "rx_freeze_s": ("totalFreezesDuration", 1.0),
         "rx_pauses": ("pauseCount", 1.0), "rx_pause_s": ("totalPausesDuration", 1.0),
         "rx_fps_received": ("framesReceived", 1.0), "rx_fps_decoded": ("framesDecoded", 1.0)}
PER_FRAME = {"rx_jb_delay_ms": ("jitterBufferDelay", "jitterBufferEmittedCount", 1000.0),
             "rx_decode_ms": ("totalDecodeTime", "framesDecoded", 1000.0),
             "rx_processing_ms": ("totalProcessingDelay", "framesDecoded", 1000.0),
             "rx_ifd_mean_ms": ("totalInterFrameDelay", "framesDecoded", 1000.0),
             "rx_qp": ("qpSum", "framesDecoded", 1.0),
             "rx_frame_bytes": ("bytesReceived", "framesReceived", 1.0)}
CURRENT = {"rx_jitter_ms": ("jitter", 1000.0), "rx_frame_width": ("frameWidth", 1.0),
           "rx_frame_height": ("frameHeight", 1.0)}
FRAME_COUNTERS = ("rx_fps_received", "rx_fps_decoded")
STATS = [c for c in list(RATES) + list(PER_FRAME) + ["rx_ifd_std_ms"] + list(CURRENT) if c not in FRAME_COUNTERS]
CONTEXT = ("rx_bitrate", "rx_packets_lost", "rx_jb_delay_ms", "rx_frame_bytes")


def _series(st, track, name, n):
    """Values of <track>-<name> aligned to the n samples of the frame counter (late starters aligned at the end)."""
    s = st.get(f"{track}-{name}")
    if not s:
        return np.full(n, np.nan)
    v = Q._vals(s["values"])
    if len(v) == n:
        return v
    if len(v) < n:
        return np.concatenate([np.full(n - len(v), np.nan), v])
    return v[-n:]


def receiver_series(label_path) -> pd.DataFrame:
    """Receiver statistics on the label grid of `label_path` (columns as in the module docstring)."""
    p = Path(label_path)
    pcs, key, _, _ = Q.label_track(p)
    track = key.rsplit("-", 1)[0]
    st = next(pc["stats"] for pc in pcs.values() if isinstance(pc, dict) and key in pc.get("stats", {}))
    ref = st.get(f"{track}-framesReceived")
    if not ref or not ref.get("startTime") or not ref.get("endTime"):
        raise ValueError(f"{p}: no framesReceived counter")
    n = len(Q._vals(ref["values"]))
    t0, t1 = pd.Timestamp(ref["startTime"]).timestamp(), pd.Timestamp(ref["endTime"]).timestamp()
    dt = Q.sample_spacing(st, track, n, ref["startTime"])
    ts = Q.sample_times(dt, t0, t1)
    gap = np.diff(ts, prepend=np.nan)
    raw = {nm: _series(st, track, nm, n) for nm in {x[0] for x in RATES.values()} | {x[0] for x in PER_FRAME.values()}
           | {x[1] for x in PER_FRAME.values()} | {x[0] for x in CURRENT.values()} | {"totalSquaredInterFrameDelay"}}
    inc = {nm: np.diff(v, prepend=np.nan) for nm, v in raw.items()}
    for v in inc.values():
        v[v < 0] = np.nan                                             # counter reset
    out = {}
    with np.errstate(all="ignore"):
        for col, (nm, mult) in RATES.items():
            out[col] = mult * inc[nm] / gap
        for col, (num, den, mult) in PER_FRAME.items():
            out[col] = np.where(inc[den] > 0, mult * inc[num] / inc[den], np.nan)
        m = inc["totalInterFrameDelay"] / inc["framesDecoded"]
        var = inc["totalSquaredInterFrameDelay"] / inc["framesDecoded"] - m ** 2
        out["rx_ifd_std_ms"] = np.where(inc["framesDecoded"] > 0, 1000.0 * np.sqrt(np.clip(var, 0, None)), np.nan)
        for col, (nm, mult) in CURRENT.items():
            out[col] = mult * raw[nm]
    return pd.DataFrame({c: Q.place_rate_on_grid(v, dt, t0, t1) for c, v in out.items()})


def delayed_features(R: pd.DataFrame, shift: int = 1, delay: int = Q.TELEMETRY_DELAY_S) -> pd.DataFrame:
    """S1 model inputs: the statistics shifted with the label (+shift) and seen `delay` s late (row s sees values up
    to s - delay, as the telemetry baseline), context transforms on CONTEXT, missing values 0."""
    D = pd.DataFrame({c: pd.Series(Q.shift_labels(R[c].to_numpy(float), shift)).shift(delay) for c in STATS})
    for c in CONTEXT:
        s = D[c]
        med10 = s.shift(1).rolling(10, min_periods=3).median()
        D[f"{c}_rel10"] = (s / (med10 + 1e-9)).where(med10.notna(), 1.0)
        D[f"{c}_m3"] = s.rolling(3, min_periods=1).mean()
        D[f"{c}_m5"] = s.rolling(5, min_periods=1).mean()
        D[f"{c}_std5"] = s.rolling(5, min_periods=2).std()
        D[f"{c}_slope5"] = (s - s.shift(4)) / 4.0
    return D.replace([np.inf, -np.inf], np.nan).fillna(0.0)
