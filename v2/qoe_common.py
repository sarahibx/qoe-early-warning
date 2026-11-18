"""Shared code for the early-warning pipeline (CMPS 342 project).

Everything that touches the *real* file formats lives in the "ADAPTER" section
(PKT_COLS, load_labels, load_packets). Everything else works on plain arrays and
was exercised on synthetic data (see make_synthetic.py).
"""
from __future__ import annotations

import ipaddress
import json
import pickle
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

# ====================================================================== ADAPTER
# Candidate column names in the packet CSV (case-insensitive, first match wins).
# If your CSV uses other names, add them here -- the loader prints what it found.
PKT_COLS = {
    "time":       ["frame.time_epoch", "time_epoch", "timestamp", "time", "ts", "frame.time_relative"],
    "length":     ["frame.len", "length", "len", "udp.length", "ip.len", "size", "packet_size"],
    "src":        ["ip.src", "src", "src_ip", "source"],
    "dst":        ["ip.dst", "dst", "dst_ip", "destination"],
    "rtp_ts":     ["rtp.timestamp", "rtp_ts", "rtp_timestamp"],
    "rtp_seq":    ["rtp.seq", "rtp_seq", "rtp.sequence", "rtp_sequence"],
    "rtp_marker": ["rtp.marker", "rtp_marker"],
    "rtp_ssrc":   ["rtp.ssrc", "rtp_ssrc"],          # --setting rtp only (rtp_features.py)
    "rtp_pt":     ["rtp.p_type", "rtp_pt", "rtp_p_type"],
}
RTP_FIELDS = ("rtp_ts", "rtp_seq", "rtp_marker", "rtp_ssrc", "rtp_pt")
BURST_GAP_S = 0.005   # inter-arrival gap that starts a new packet burst (heuristic)


def _pick(cols_lower: dict, cands: list[str]):
    return next((cols_lower[c] for c in cands if c in cols_lower), None)


def _is_private(ip: str) -> bool:
    try:
        return ipaddress.ip_address(str(ip).split(",")[0].strip()).is_private
    except ValueError:
        return False


LABEL_MODES = ("series", "counter", "counter_dt", "received_dt")
# series:      framesPerSecond samples, sample k placed at second k (original; drops unreported seconds)
# counter:     diff(framesDecoded) / MEAN sample spacing (superseded: late samples look like fps drops)
# counter_dt:  diff(framesDecoded) / REAL sample spacing, placed on the 1 Hz grid by real sample time (v1 label)
# received_dt: diff(framesReceived) / REAL sample spacing on the same video track, same grid and the same
#              missing-sample rules as counter_dt (protocol v2 label, E11)
DT_MIN, DT_MAX = 0.2, 5.0     # plausible stats-sample spacing (s)

# ---------------------------------------------------------------- protocol v2 settings (set by the scripts' flags)
LABELS = {"received": "received_dt", "decoded": "counter_dt"}   # --label
LABEL = "received"
WINDOWS = ("corrected", "exact", "v1")
WINDOW = "corrected"          # --window: corrected = s + h + 1 <= t <= s + WMAX + 1 (v2 default);
                              # exact = onset exactly at t = s + h + 1 (first v2 rule, E12); v1 = s + h <= t <= s + 10
WMAX = 10                     # --wmax: upper limit of the corrected window (onset at most WMAX + 1 s after row s)
PROCESSING_S = 0.083          # max feature + inference time per row (docs/AUDIT_FINDINGS_2.md); delivered warning = lead - p
MIN_CALLS_WITH_ONSET = 20     # report builders: an app-and-setting cell with fewer calls containing an onset is
                              # descriptive (counts and point estimates only, no CI, no ranking)


def is_descriptive(calls_with_onset) -> bool:
    """Pre-set inclusion rule: fewer than MIN_CALLS_WITH_ONSET calls with an onset -> descriptive cell."""
    return calls_with_onset is not None and int(calls_with_onset) < MIN_CALLS_WITH_ONSET


SETTINGS = ("ipudp", "rtp")
SETTING = "ipudp"             # --setting: ipudp = IP/UDP features only; rtp = the same plus rtp_features.RTP_BASE
                              # and their context transforms. Ground rule: a model script may use --setting rtp only
                              # once it passes allow_rtp=True, after the protocol was frozen (tag protocol-v2-frozen);
                              # so far only 05_cv_eval.py does. Every other script still refuses --setting rtp.
TELEMETRY_DELAY_S = 1         # privileged telemetry baseline: row s sees received-fps labels up to s - 1 only


def telemetry_features(fps: np.ndarray, delay: int = TELEMETRY_DELAY_S) -> np.ndarray:
    """Inputs of the privileged receiver-telemetry baseline (PROTOCOL_V2.md section 6): row s uses only the labels
    fps[: s - delay + 1], i.e. receiver statistics that reach the observer `delay` seconds late. Not observable by a
    passive network observer and not an upper bound; it shows how forecastable onsets are from the quality's own past.
    Columns (x = the latest visible value, fps[s - delay]): x and the four values before it; the median of the 10
    visible values before x (>= 3 present); x and its two predecessors divided by that median; the minimum of the last
    3 visible values divided by it; the 4-step slope; and the count of missing values among the last 5. Missing
    values and undefined ratios become 0, as for the traffic features."""
    x = pd.Series(np.asarray(fps, float)).shift(delay)
    lags = [x.shift(k) for k in range(5)]
    base = x.shift(1).rolling(10, min_periods=3).median()
    with np.errstate(all="ignore"):
        cols = lags + [base] + [lags[k] / base for k in range(3)] + [
            x.rolling(3, min_periods=1).min() / base,
            (x - x.shift(4)) / 4.0,
            # missing labels only: the slots before the first label (index < delay) are not missing
            (x.isna() & (np.arange(len(x)) >= delay)).astype(float).rolling(5, min_periods=1).sum()]
    T = np.column_stack([c.to_numpy(float) for c in cols])
    T[~np.isfinite(T)] = 0.0
    return T


def set_protocol(label: str | None = None, window: str | None = None, wmax: int | None = None,
                 setting: str | None = None):
    global LABEL, WINDOW, WMAX, SETTING
    if setting is not None:
        if setting not in SETTINGS:
            raise ValueError(f"unknown setting {setting}")
        SETTING = setting
    if label is not None:
        if label not in LABELS:
            raise ValueError(f"unknown label {label}")
        LABEL = label
    if window is not None:
        if window not in WINDOWS:
            raise ValueError(f"unknown window {window}")
        WINDOW = window
    if wmax is not None:
        WMAX = int(wmax)


def label_mode() -> str:
    return LABELS[LABEL]


def add_protocol_args(ap):
    """--label received|decoded, --window corrected|exact|v1 and --wmax (defaults: protocol v2)."""
    ap.add_argument("--label", choices=list(LABELS), default="received",
                    help="received: fps from framesReceived (v2 primary); decoded: from framesDecoded (v1, sensitivity)")
    ap.add_argument("--window", choices=list(WINDOWS), default="corrected",
                    help="corrected: credited if s + h + 1 <= t <= s + wmax + 1; exact: only t = s + h + 1; "
                         "v1: s + h <= t <= s + 10")
    ap.add_argument("--wmax", type=int, default=10, help="upper limit of the corrected window (default 10)")
    ap.add_argument("--setting", choices=list(SETTINGS), default="ipudp",
                    help="ipudp: IP/UDP features; rtp: IP/UDP + RTP features (only scripts that allow it)")
    return ap


def protocol_from_args(a, allow_rtp: bool = False) -> dict:
    """Apply the protocol flags. A model script passes allow_rtp=True only once it supports the RTP setting under the
    frozen protocol (05_cv_eval.py); every other script still stops on --setting rtp."""
    setting = getattr(a, "setting", None) or "ipudp"
    if setting == "rtp" and not allow_rtp:
        raise SystemExit("--setting rtp: this script does not support the RTP setting yet (ground rule: only scripts "
                         "that pass allow_rtp=True, see PROTOCOL_V2.md); 05_cv_eval.py does")
    set_protocol(getattr(a, "label", None), getattr(a, "window", None), getattr(a, "wmax", None), setting)
    return dict(label=LABEL, label_mode=label_mode(), window=WINDOW, wmax=WMAX, processing_s=PROCESSING_S,
                setting=SETTING)


def sample_spacing(st: dict, track: str, n: int, start_time: str):
    """Real spacing (s) of each stats sample k (k >= 1), recovered from counter/rate pairs whose rates
    webrtc-internals computes with the true sample timestamps: dt_k = delta(counter)_k / rate_k. Pairs are
    tried in order -- video packets, video bytes, then the packets of any audio inbound-rtp track of the
    same peer connection (audio keeps flowing during video freezes). NaN where no pair moved."""
    pairs = [(f"{track}-packetsReceived", f"{track}-[packetsReceived/s]", 1.0),
             (f"{track}-bytesReceived", f"{track}-[bytesReceived_in_bits/s]", 8.0)]
    for k, s in st.items():
        if isinstance(s, dict) and s.get("statsType") == "inbound-rtp" and k.endswith("-packetsReceived") \
                and not k.startswith(track + "-"):
            base = k.rsplit("-", 1)[0]
            pairs.append((k, f"{base}-[packetsReceived/s]", 1.0))
    dt = np.full(n, np.nan)
    for ck, rk, mult in pairs:
        c, r = st.get(ck), st.get(rk)
        if not (c and r) or c.get("startTime") != start_time or r.get("startTime") != start_time:
            continue
        cv, rv = _vals(c["values"]), _vals(r["values"])
        if len(cv) != n or len(rv) != n:
            continue
        with np.errstate(all="ignore"):
            d = mult * np.diff(cv, prepend=np.nan) / rv
        d[~((d >= DT_MIN) & (d <= DT_MAX))] = np.nan
        fill = np.isnan(dt) & ~np.isnan(d)
        dt[fill] = d[fill]
    dt[0] = np.nan
    return dt


def counter_fps_real_dt(st: dict, track: str, p=None, counter: str = "framesDecoded") -> pd.DataFrame:
    """fps from a cumulative frame counter (framesDecoded, or framesReceived for the v2 label) divided by each
    sample's real spacing, on a 1 Hz grid.

    Sample times are rebuilt from the real spacings (unknown spacings get the remaining time shared
    equally) and rescaled to the series' start/end times. Each sample's fps lands on the grid second
    nearest its time; two samples in one second are pooled (frames / time); a grid second that receives
    no sample is NaN, never 0 fps."""
    ck = f"{track}-{counter}"
    s = st.get(ck)
    if not s or not s.get("startTime") or not s.get("endTime"):
        raise ValueError(f"{p}: no {counter} counter for track {track}")
    c = _vals(s["values"])
    n = len(c)
    if n < 2:
        raise ValueError(f"{p}: {counter} too short")
    t0 = pd.Timestamp(s["startTime"]).timestamp()
    t1 = pd.Timestamp(s["endTime"]).timestamp()
    dt = sample_spacing(st, track, n, s["startTime"])
    return place_on_grid(c, dt, t0, t1)


def sample_times(dt: np.ndarray, t0: float, t1: float) -> np.ndarray:
    """Sample times rebuilt from real spacings, exactly as place_on_grid does."""
    n = len(dt)
    d = dt.copy()
    d[0] = np.nan
    known = ~np.isnan(d[1:])
    span = t1 - t0
    rest = span - np.nansum(d[1:])
    n_unk = int((~known).sum())
    if n_unk:
        d[1:][~known] = rest / n_unk if rest > DT_MIN * n_unk else span / (n - 1)
    d[1:] *= span / d[1:].sum() if d[1:].sum() > 0 else 1.0
    return t0 + np.concatenate([[0.0], np.cumsum(d[1:])])


def place_rate_on_grid(v: np.ndarray, dt: np.ndarray, t0: float, t1: float) -> np.ndarray:
    """A per-sample rate series (e.g. [bytesReceived_in_bits/s]) on the same 1 Hz grid as the labels."""
    ts = sample_times(dt, t0, t1)
    n_grid = int(np.floor(t1 - t0 + 1e-6)) + 1
    g = np.rint(ts - t0).astype(int)
    out, cnt = np.zeros(n_grid), np.zeros(n_grid)
    for k in range(len(v)):
        if 0 <= g[k] < n_grid and not np.isnan(v[k]):
            out[g[k]] += v[k]
            cnt[g[k]] += 1
    with np.errstate(all="ignore"):
        return np.where(cnt > 0, out / cnt, np.nan)


def place_on_grid(c: np.ndarray, dt: np.ndarray, t0: float, t1: float) -> pd.DataFrame:
    """Shared by counter_fps_real_dt and the unit test: counter values c (cumulative frames), per-sample
    spacing dt (NaN = unknown; dt[0] ignored), series start/end -> DataFrame[t, fps] on the 1 Hz grid."""
    n = len(c)
    d = dt.copy()
    d[0] = np.nan
    known = ~np.isnan(d[1:])
    span = t1 - t0
    rest = span - np.nansum(d[1:])
    n_unk = int((~known).sum())
    if n_unk:
        d[1:][~known] = rest / n_unk if rest > DT_MIN * n_unk else span / (n - 1)
    scale = span / d[1:].sum() if d[1:].sum() > 0 else 1.0
    d[1:] *= scale
    ts = t0 + np.concatenate([[0.0], np.cumsum(d[1:])])
    frames = np.diff(c, prepend=np.nan)
    frames[frames < 0] = np.nan                      # counter reset
    n_grid = int(np.floor(span + 1e-6)) + 1
    g = np.rint(ts - t0).astype(int)
    fr_sum, dt_sum = np.zeros(n_grid), np.zeros(n_grid)
    hit = np.zeros(n_grid, bool)
    for k in range(1, n):
        if 0 <= g[k] < n_grid and not np.isnan(frames[k]):
            fr_sum[g[k]] += frames[k]
            dt_sum[g[k]] += d[k]
            hit[g[k]] = True
    with np.errstate(all="ignore"):
        fps = np.where(hit & (dt_sum > 0), fr_sum / dt_sum, np.nan)
    return pd.DataFrame({"t": t0 + np.arange(n_grid), "fps": fps})


def load_labels(path: str | Path, mode: str = "series") -> pd.DataFrame:
    """Per-second ground truth -> DataFrame[t (epoch s or NaN), fps]."""
    p = Path(path)
    if p.suffix.lower() == ".json":
        return _labels_from_webrtc_json(p, mode)
    df = pd.read_csv(p)
    low = {c.lower(): c for c in df.columns}
    fcol = _pick(low, ["framesreceivedpersecond", "fps", "frames_per_second", "framespersecond"])
    if fcol is None:
        raise ValueError(f"{p}: no fps column; found {list(df.columns)}")
    tcol = _pick(low, ["time", "timestamp", "t", "epoch"])
    out = pd.DataFrame({"fps": pd.to_numeric(df[fcol], errors="coerce")})
    out["t"] = pd.to_numeric(df[tcol], errors="coerce") if tcol else np.nan
    return out


def _vals(v) -> np.ndarray:
    if isinstance(v, str):
        v = json.loads(v)
    return np.asarray([np.nan if x is None else x for x in v], dtype=float)


def _labels_from_webrtc_json(p: Path, mode: str = "series") -> pd.DataFrame:
    """Parser for a chrome://webrtc-internals dump (vcaml schema).

    Verified against real in-lab and real-world files for meet/teams/webex. Each stat series
    is keyed by a short per-track code, not by a descriptive name (e.g. 'IT01V2416075018-
    framesPerSecond'), so "inbound" must be read from that series' own 'statsType' field
    ('inbound-rtp'), not guessed from the key string. A first attempt matched on the key
    string alone and found nothing on every one of 4554 real calls.
    Expected: PeerConnections -> <id> -> stats -> {key: {statsType, startTime, endTime,
    values}}. If it fails the error lists the keys it saw.
    """
    pcs, key, s, v = label_track(p)
    if mode in ("counter_dt", "received_dt"):
        st = next(pc["stats"] for pc in pcs.values() if isinstance(pc, dict) and key in pc.get("stats", {}))
        return counter_fps_real_dt(st, key.rsplit("-", 1)[0], p,
                                   counter="framesDecoded" if mode == "counter_dt" else "framesReceived")
    return _labels_from_track(pcs, key, s, v, p, mode)


def label_track(p: Path):
    """The inbound video track every label mode uses: the inbound-rtp framesReceivedPerSecond series with the most
    frames, else framesPerSecond, else the cumulative framesReceived counter. Returns (pcs, key, series, values)."""
    p = Path(p)
    d = json.loads(p.read_text())
    pcs = d.get("PeerConnections", d)
    cands, seen = [], []
    for pc in pcs.values():
        if not isinstance(pc, dict):
            continue
        for key, s in pc.get("stats", {}).items():
            if not (isinstance(s, dict) and "values" in s):
                continue
            seen.append(key)
            if s.get("statsType") != "inbound-rtp":
                continue
            k = key.lower()
            for pri, name in enumerate(("framesreceivedpersecond", "framespersecond")):
                if k.endswith(name):
                    v = _vals(s["values"])
                    cands.append((pri, -np.nansum(v), key, s, v))
            if k.endswith("framesreceived"):          # cumulative counter fallback
                v = np.diff(_vals(s["values"]), prepend=np.nan)
                cands.append((2, -np.nansum(np.abs(v)), key, s, v))
    if not cands:
        raise ValueError(f"{p}: no inbound video frame-rate stat found; first keys: {seen[:8]}")
    cands.sort(key=lambda c: (c[0], c[1]))
    _, _, key, s, v = cands[0]
    return pcs, key, s, v


def _labels_from_track(pcs, key, s, v, p, mode):
    if mode == "counter":
        # framesPerSecond is omitted by Chrome in some seconds (15-18% of in-lab calls have gaps), so its samples
        # are not 1 Hz. The cumulative framesDecoded counter of the same track is sampled every second on the
        # same grid as the bitrate stats; fps = frames decoded since the previous sample / sample spacing.
        st = next(pc["stats"] for pc in pcs.values() if isinstance(pc, dict) and key in pc.get("stats", {}))
        ck = key.rsplit("-", 1)[0] + "-framesDecoded"
        if ck not in st or not st[ck].get("startTime") or not st[ck].get("endTime"):
            raise ValueError(f"{p}: no framesDecoded counter for track {key}")
        c = _vals(st[ck]["values"])
        t0 = pd.Timestamp(st[ck]["startTime"]).timestamp()
        t1 = pd.Timestamp(st[ck]["endTime"]).timestamp()
        if len(c) < 2:
            raise ValueError(f"{p}: framesDecoded too short")
        t = np.linspace(t0, t1, len(c))
        dt = (t1 - t0) / (len(c) - 1)
        f = np.concatenate([[np.nan], np.diff(c) / dt])
        f[f < 0] = np.nan                          # counter reset
        return pd.DataFrame({"t": t, "fps": f})
    t0 = pd.Timestamp(s["startTime"]).timestamp() if s.get("startTime") else np.nan
    t1 = pd.Timestamp(s["endTime"]).timestamp() if s.get("endTime") else np.nan
    if not np.isnan(t0) and not np.isnan(t1) and len(v) > 1:
        t = np.linspace(t0, t1, len(v))         # values are spaced ~1s apart but not exactly
    elif not np.isnan(t0):
        t = t0 + np.arange(len(v))
    else:
        t = np.full(len(v), np.nan)
    return pd.DataFrame({"t": t, "fps": v})


VARIANTS = ("combined", "down", "up", "both")
CLIENT_TOP_MIN = 0.95     # flag a call if the client address is in < 95% of packets
CLIENT_CLOSE = 0.95       # ... or if the second address is in >= 95% of the client's share


def identify_client(src: pd.Series, dst: pd.Series) -> dict:
    """Hashed captures: client = the address present (as source or destination) in the most packets.

    A call is usually the client talking to one relay, so the relay is present in almost as many packets.
    Tie-break: among addresses within CLIENT_CLOSE of the top share, take the one with the most distinct
    peers (the client also talks to STUN/other servers; a relay talks only to the client). Flags:
    client_flag_low  the chosen address is in < CLIENT_TOP_MIN of packets;
    client_flag_tie  the tie-break could not separate the candidates (equal peer counts)."""
    src, dst = src.astype(str), dst.astype(str)
    pres = pd.concat([src, dst[dst != src]]).value_counts()
    n = len(src)
    cand = [a for a in pres.index[:5] if pres[a] >= CLIENT_CLOSE * pres.iloc[0]]
    peers = {a: len(set(dst[src == a]) | set(src[dst == a])) for a in cand}
    best = max(cand, key=lambda a: (peers[a], pres[a]))
    tie = sum(1 for a in cand if peers[a] == peers[best]) > 1
    others = [a for a in pres.index if a != best]
    return dict(client_ip=best, client_share=float(pres[best] / n),
                second_share=float(pres[others[0]] / n) if others else 0.0,
                n_candidates=len(cand), client_peers=int(peers[best]),
                second_peers=int(max([peers[a] for a in cand if a != best], default=0)),
                client_flag_low=bool(pres[best] / n < CLIENT_TOP_MIN), client_flag_tie=bool(tie))


def load_packets(path: str | Path, client_ip: str | None = None, hashed_client: bool = False):
    """Packet CSV -> (DataFrame[time, length, src, dst, down, rtp_*], meta).

    hashed_client=False (the original behaviour, used by the frozen "combined" results): the client is the
    first private address; vcaml addresses are hashed, so none is found and every packet is "down".
    hashed_client=True: the client is identify_client(); down = dst is the client and src is not."""
    head = pd.read_csv(path, nrows=0)
    low = {c.lower(): c for c in head.columns}
    chosen = {k: _pick(low, v) for k, v in PKT_COLS.items()}
    for must in ("time", "length"):
        if chosen[must] is None:
            raise ValueError(f"{path}: no '{must}' column; found {list(head.columns)}")
    use = [c for c in chosen.values() if c]
    df = pd.read_csv(path, usecols=use)
    df = df.rename(columns={v: k for k, v in chosen.items() if v})
    for c in RTP_FIELDS:                       # tshark writes repeated fields comma-separated: keep the first
        if c in df:
            s = df[c].astype(str).str.split(",").str[0].str.strip()
            df[c] = s.where(~s.isin(["nan", "", "None"]))
    for c in ("time", "length", "rtp_ts", "rtp_seq", "rtp_pt"):
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    if "rtp_marker" in df:
        df["rtp_marker"] = pd.to_numeric(
            df["rtp_marker"].replace({"True": 1, "False": 0, True: 1, False: 0}), errors="coerce")
    # stable: packets with the same capture time keep their capture (CSV) order -- the RTP features depend on
    # arrival order; the IP/UDP features (counts, sizes, gaps) do not (fix 2026-10-20, see CHANGELOG)
    df = df.dropna(subset=["time", "length"]).sort_values("time", kind="stable").reset_index(drop=True)

    meta = {"time_is_epoch": ("relative" not in str(chosen["time"]).lower()) and df["time"].median() > 1e8,
            "direction": "known"}
    if "src" in df and "dst" in df and hashed_client and client_ip is None and len(df):
        info = identify_client(df["src"], df["dst"])
        meta.update(info)
        client_ip = info["client_ip"]
        s, d = df["src"].astype(str), df["dst"].astype(str)
        df["down"] = (d == client_ip) & (s != client_ip)
        df = df[(d == client_ip) | (s == client_ip)].reset_index(drop=True)   # drop packets not involving the client
        meta["direction"] = "hashed-client"
    elif "src" in df and "dst" in df:
        if client_ip is None:
            ips = pd.concat([df["src"], df["dst"]]).dropna().astype(str).value_counts()
            priv = [ip for ip in ips.index[:30] if _is_private(ip)]
            client_ip = priv[0] if priv else None
        if client_ip is None:
            meta["direction"] = "unknown"
            df["down"] = True
        else:
            df["down"] = df["dst"].astype(str) == client_ip
    else:
        meta["direction"] = "unknown"
        df["down"] = True
    meta["client_ip"] = client_ip
    down = df[df["down"]]
    meta["rtp_frac"] = float(down["rtp_ts"].notna().mean()) if ("rtp_ts" in df and len(down)) else 0.0
    meta["has_rtp_cols"] = all(c in df for c in ("rtp_ts", "rtp_seq", "rtp_marker"))
    return df, meta


# ============================================================ per-second features
def second_features(pk: pd.DataFrame, t0: float, n: int, with_rtp: bool = False,
                    variant: str = "combined") -> pd.DataFrame:
    """IP/UDP features per 1-second bin of the label grid (bin k = [t0+k, t0+k+1)).

    variant (see VARIANTS):
      combined  original behaviour: statistics of pk["down"] packets plus up_* columns (with hashed
                addresses every packet is "down", so this is both directions mixed and up_* are zero);
      down      statistics of downlink packets only; no up_* columns;
      up        the same statistics computed on uplink packets only; no up_* columns;
      both      downlink statistics plus uplink counts and the uplink/downlink ratios (up_pkts, up_bytes,
                up_down_ratio, up_down_pkt_ratio)."""
    if variant not in VARIANTS:
        raise ValueError(f"unknown variant {variant}")
    if variant == "up":
        pk = pk.assign(down=~pk["down"].astype(bool))
    sec = np.floor(pk["time"].to_numpy() - t0).astype(int)
    ok = (sec >= 0) & (sec < n)
    pk = pk.loc[ok].copy()
    pk["sec"] = sec[ok]
    down, up = pk[pk["down"]], pk[~pk["down"]]
    idx = pd.RangeIndex(n)
    F = pd.DataFrame(index=idx)
    g = down.groupby("sec")["length"]
    F["pkts"] = g.size().reindex(idx, fill_value=0)
    F["bytes"] = g.sum().reindex(idx, fill_value=0)
    for name, fn in (("len_mean", "mean"), ("len_std", "std"), ("len_min", "min"),
                     ("len_max", "max"), ("len_med", "median")):
        F[name] = getattr(g, fn)().reindex(idx)
    d2 = pd.DataFrame({"sec": down["sec"].to_numpy(), "iat": down["time"].diff().to_numpy()})
    gi = d2.groupby("sec")["iat"]
    F["iat_mean"] = gi.mean().reindex(idx)
    F["iat_std"] = gi.std().reindex(idx)
    F["iat_max"] = gi.max().reindex(idx)
    d2["burst"] = (d2["iat"] > BURST_GAP_S).astype(int)
    F["bursts"] = d2.groupby("sec")["burst"].sum().reindex(idx, fill_value=0)
    F["up_pkts"] = up.groupby("sec").size().reindex(idx, fill_value=0)
    F["up_bytes"] = up.groupby("sec")["length"].sum().reindex(idx, fill_value=0)
    F["up_down_ratio"] = F["up_bytes"] / (F["bytes"] + 1.0)
    F["silent"] = (F["pkts"] == 0).astype(int)
    if with_rtp and "rtp_ts" in down:
        r = down.dropna(subset=["rtp_ts"])
        gr = r.groupby("sec")
        F["rtp_uniq_ts"] = gr["rtp_ts"].nunique().reindex(idx, fill_value=0)
        if "rtp_marker" in r:
            F["rtp_markers"] = gr["rtp_marker"].sum().reindex(idx, fill_value=0)
        if "rtp_seq" in r:
            dq = r["rtp_seq"].diff()
            ooo = pd.DataFrame({"sec": r["sec"].to_numpy(), "o": ((dq < 0) & (dq > -30000)).astype(int).to_numpy()})
            F["rtp_ooo"] = ooo.groupby("sec")["o"].sum().reindex(idx, fill_value=0)
    if variant == "both":
        F["up_down_pkt_ratio"] = F["up_pkts"] / (F["pkts"] + 1.0)
    elif variant in ("down", "up"):
        F = F.drop(columns=["up_pkts", "up_bytes", "up_down_ratio"])
    return F.fillna(0.0)


def add_context(F: pd.DataFrame) -> pd.DataFrame:
    """Causal context features: everything at second s uses seconds <= s only."""
    out = F.copy()
    for c in ("pkts", "bytes", "bursts", "iat_mean"):
        s = F[c]
        med10 = s.shift(1).rolling(10, min_periods=3).median()
        out[f"{c}_rel10"] = (s / (med10 + 1e-9)).where(med10.notna(), 1.0)
        out[f"{c}_m3"] = s.rolling(3, min_periods=1).mean()
        out[f"{c}_m5"] = s.rolling(5, min_periods=1).mean()
        out[f"{c}_std5"] = s.rolling(5, min_periods=2).std()
        out[f"{c}_slope5"] = (s - s.shift(4)) / 4.0
    return out.replace([np.inf, -np.inf], 0.0).fillna(0.0)


# =============================================================== call container
@dataclass
class Call:
    call_id: str
    dataset: str
    app: str
    group: str
    fps: np.ndarray
    X: pd.DataFrame
    meta: dict


def best_lag(a: np.ndarray, b: np.ndarray, max_lag: int = 5):
    """Lag (s) of `a` relative to `b` with max Pearson correlation, plus corr at lag 0."""
    def corr(x, y):
        m = ~(np.isnan(x) | np.isnan(y))
        if m.sum() < 20 or np.std(x[m]) == 0 or np.std(y[m]) == 0:
            return np.nan
        return float(np.corrcoef(x[m], y[m])[0, 1])
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    res = {}
    for L in range(-max_lag, max_lag + 1):
        if abs(L) >= n:            # too short to overlap at this lag (e.g. calls under max_lag s)
            res[L] = np.nan
            continue
        x = a[max(L, 0): n + min(L, 0)]
        y = b[max(-L, 0): n + min(-L, 0)]
        res[L] = corr(x, y)
    valid = {k: v for k, v in res.items() if not np.isnan(v)}
    if not valid:
        return np.nan, np.nan
    return max(valid, key=valid.get), res.get(0, np.nan)


CORRECTED_LABELS = "counter_dt"   # v1 label mode; v2 scripts use label_mode() (default received_dt)


def build_calls(row, with_rtp: bool, variants=("combined",), client_ip: str | None = None,
                labels: str | None = None, setting: str | None = None) -> dict:
    """Build one Call per feature variant from a single read of the label and packet files.

    "combined" keeps the original pipeline exactly (framesPerSecond labels, no client identification), so
    the frozen results stay reproducible. "down"/"up"/"both" use the corrected pipeline: client identified
    from the hashed addresses and fps from the framesDecoded counter on the full 1 Hz grid.
    setting "rtp" (hashed-client variants only): the IP/UDP feature matrix unchanged, followed by the RTP features
    of rtp_features.rtp_block; the call's RTP eligibility and stream selection go to meta, the raw (NaN-keeping)
    RTP features to meta["rtp_raw"]."""
    labels = labels or label_mode()
    setting = setting or SETTING
    out, cache_pk, labs = {}, {}, {}
    for variant in variants:
        hashed = variant != "combined"
        mode = labels if hashed else "series"
        if mode not in labs:
            labs[mode] = load_labels(row["label_path"], mode)
        lab = labs[mode]
        n = len(lab)
        fps = lab["fps"].to_numpy(dtype=float)
        if hashed not in cache_pk:
            cache_pk[hashed] = load_packets(row["net_csv"], client_ip, hashed_client=hashed)
        pk, pm = cache_pk[hashed]
        if hashed and pm.get("direction") != "hashed-client":
            raise ValueError(f"{row['call_id']}: could not identify the client address")
        if lab["t"].notna().all() and pm["time_is_epoch"]:
            t0, align = float(lab["t"].iloc[0]), "absolute"
        else:
            t0, align = float(pk["time"].min()), "assumed"   # cannot verify alignment
        X = second_features(pk, t0, n, with_rtp=with_rtp, variant=variant)
        lag, c0 = best_lag(X["bytes"].to_numpy(float), fps)
        meta = dict(pm, align=align, n_sec=n, variant=variant,
                    pkt_cover=float((X["pkts"] > 0).mean()),
                    start_gap_s=float(pk["time"].min() - t0),
                    best_lag=lag, corr_lag0=c0)
        XC = add_context(X)
        if setting == "rtp" and hashed:
            import rtp_features as RF
            RC, R, info = RF.rtp_block(pk, t0, n)
            XC = pd.concat([XC, RC.set_index(XC.index)], axis=1)
            meta.update(info, rtp_raw=R, setting="rtp")
        out[variant] = Call(str(row["call_id"]), str(row["dataset"]), str(row["app"]),
                            str(row.get("group", row["call_id"])), fps, XC, meta)
    return out


def build_call(row, with_rtp: bool, client_ip: str | None = None, variant: str = "combined",
               labels: str | None = None, setting: str | None = None) -> Call:
    return build_calls(row, with_rtp, (variant,), client_ip, labels, setting)[variant]


def shift_labels(fps: np.ndarray, S: int) -> np.ndarray:
    """Label shift S: label at second t := original fps at t+S (labels moved S s earlier vs the packets);
    the array keeps its length (NaN-padded at the end)."""
    if not S:
        return fps
    return np.concatenate([fps[S:], np.full(min(S, len(fps)), np.nan)])


def add_variant_args(ap):
    """Common CLI flags: --variant (feature variant / cache) and --label-shift."""
    ap.add_argument("--variant", choices=VARIANTS, default="down",
                    help="down/up/both: corrected pipeline (hashed-client direction, counter fps); "
                         "combined: original pipeline, reproduces the frozen results")
    ap.add_argument("--label-shift", type=int, default=0,
                    help="label at second t := fps at t+S (labels moved S s earlier vs the packets)")
    return ap


def cache_dir_for(cache_dir: str | Path, variant: str = "combined", labels: str | None = None,
                  setting: str | None = None) -> Path:
    """Each feature variant and label mode has its own cache: <cache> for the original "combined" pipeline,
    <cache>_<variant> for the decoded labels (counter_dt, shared with v1), <cache>_<variant>_recv for the v2
    received-frame labels, <cache>_<variant>_meandt for the superseded mean-spacing counter labels; the rtp
    setting appends _rtp (its IP/UDP columns are identical to the ipudp cache's)."""
    labels = labels or label_mode()
    setting = setting or SETTING
    if variant == "combined":
        return Path(cache_dir)
    return Path(f"{cache_dir}_{variant}" + {"counter": "_meandt", "received_dt": "_recv"}.get(labels, "")
                + ("_rtp" if setting == "rtp" else ""))


def cache_file(cache: Path, row, with_rtp: bool) -> Path:
    return cache / f"{row['dataset']}__{row['call_id']}__rtp{int(with_rtp)}.pkl"


def load_all(manifest: pd.DataFrame, cache_dir: str | Path, with_rtp: bool = False,
             client_ip: str | None = None, variant: str = "combined", labels: str | None = None,
             setting: str | None = None):
    """Load (and cache) every call. Returns (calls, failures[list of (call_id, error)])."""
    labels = labels or label_mode()
    setting = setting or SETTING
    cache = cache_dir_for(cache_dir, variant, labels, setting)
    cache.mkdir(parents=True, exist_ok=True)
    calls, fails = [], []
    for _, row in manifest.iterrows():
        f = cache_file(cache, row, with_rtp)
        try:
            if f.exists():
                calls.append(pickle.loads(f.read_bytes()))
                continue
            c = build_call(row, with_rtp, client_ip, variant, labels, setting)
            f.write_bytes(pickle.dumps(c))
            calls.append(c)
        except Exception as e:  # keep going; the audit reports failures
            fails.append((str(row["call_id"]), f"{type(e).__name__}: {e}"))
    return calls, fails


# ============================================================ events (item 3)
@dataclass(frozen=True)
class EventDef:
    name: str
    mode: str = "relative"      # "relative": drop vs stable baseline; "fixed": fps < fixed_fps
    drop: float = 0.40
    fixed_fps: float = 15.0
    persist: int = 2            # consecutive 1-Hz samples (= seconds) required
    base_win: int = 10          # baseline = median of the last base_win non-degraded seconds
    base_min: int = 5
    min_base_fps: float = 10.0  # no events if the call was not delivering video (camera off)
    startup: int = 10           # seconds ignored at call start


PRIMARY = EventDef("primary: drop>=40%, 2s")


def detect_events(fps: np.ndarray, ed: EventDef = PRIMARY):
    """Return (onsets, ends, degraded_mask). Onset = first second of a qualifying run."""
    return detect_events_ext(fps, ed)[:3]


def detect_events_ext(fps: np.ndarray, ed: EventDef = PRIMARY):
    """Like detect_events but also returns the baseline used at every second (NaN before one exists)."""
    n = len(fps)
    deg = np.zeros(n, bool)
    bases = np.full(n, np.nan)
    stable: list[float] = []
    for t in range(ed.startup, n):
        x = fps[t]
        if np.isnan(x):
            continue
        base = np.median(stable[-ed.base_win:]) if len(stable) >= ed.base_min else np.nan
        bases[t] = base
        if np.isnan(base) or base < ed.min_base_fps:
            flag = False
        elif ed.mode == "relative":
            flag = x <= (1.0 - ed.drop) * base
        else:
            flag = (x < ed.fixed_fps) and (base >= ed.fixed_fps)
        deg[t] = flag
        if not flag:
            stable.append(x)
    onsets, ends = [], []
    t = 0
    while t < n:
        if deg[t]:
            u = t
            while u + 1 < n and deg[u + 1]:
                u += 1
            if u - t + 1 >= ed.persist:
                onsets.append(t)
                ends.append(u)
            t = u + 1
        else:
            t += 1
    return np.array(onsets, int), np.array(ends, int), deg, bases


def valid_mask(fps, onsets, ends, startup=PRIMARY.startup) -> np.ndarray:
    """Seconds where an alarm is scored: not startup, label present, not inside an ongoing event."""
    v = np.ones(len(fps), bool)
    v[:startup] = False
    v[np.isnan(fps)] = False
    for a, b in zip(onsets, ends):
        v[a:b + 1] = False
    return v


RECOVER_FRAC = 0.8   # an episode lasts until fps is back above RECOVER_FRAC x the baseline at its onset


def episode_mask(fps, onsets, ends, bases, rec: float = RECOVER_FRAC) -> np.ndarray:
    """True from each onset until fps recovers above rec x baseline (longer than the detected run)."""
    n = len(fps)
    m = np.zeros(n, bool)
    for a, b in zip(onsets, ends):
        u, thr = b, rec * bases[a]
        while u + 1 < n and not np.isnan(fps[u + 1]) and fps[u + 1] <= thr:
            u += 1
        m[a:u + 1] = True
    return m


def valid_mask_recover(fps, onsets, ends, bases, startup=PRIMARY.startup, rec: float = RECOVER_FRAC) -> np.ndarray:
    """valid_mask, but an episode ends only once fps recovers above rec x baseline."""
    v = np.ones(len(fps), bool)
    v[:startup] = False
    v[np.isnan(fps)] = False
    v[episode_mask(fps, onsets, ends, bases, rec)] = False
    return v


def window_rows(t: int, h: int, L: int = None, window: str | None = None) -> tuple[int, int]:
    """Rows s whose alarm may be credited for an onset at label second t, inclusive [lo, hi]. Row s holds the
    packets up to t0+s+1 and the onset second starts at t0+t, so an alarm on row s gives t - s - 1 s of warning.
      corrected (v2 default): t - WMAX - 1 <= s <= t - h - 1, i.e. at least h s and at most WMAX s of warning;
      exact:                  s = t - h - 1 only (exactly h s of warning);
      v1:                     t - L <= s <= t - h (L default LEAD_MAX_S; includes alarms with h - 1 s of warning,
                              0 s at h = 1).
    L applies to v1 only; the corrected window uses WMAX (--wmax)."""
    window = window or WINDOW
    if window == "corrected":
        return t - WMAX - 1, t - h - 1
    if window == "exact":
        return t - h - 1, t - h - 1
    return t - (LEAD_MAX_S if L is None else L), t - h


def make_targets(n, onsets, h, L=None) -> np.ndarray:
    """Training target: y[s] = 1 iff row s may be credited for some onset (the same window_rows as the matching:
    corrected: s + h + 1 <= t <= s + WMAX + 1; exact: t = s + h + 1; v1: s + h <= t <= s + L)."""
    y = np.zeros(n, int)
    for t in onsets:
        lo, hi = window_rows(int(t), h, L)
        lo = max(0, lo)
        if hi >= lo:
            y[lo:hi + 1] = 1
    return y


# ============================================ alarm matching rule (item 2)
COOLDOWN_S = 5     # after an alarm fires, no new alarm for this many seconds
LEAD_MAX_S = 10    # L: alarm is useful only if the event follows within L seconds (v1 window)
DW_SHARES = (3, 5)  # score_call counts onsets warned with delivered warning >= x s (warned_dw<x>)


def fire_alarms(flag: np.ndarray, allowed: np.ndarray, cooldown: int = COOLDOWN_S) -> np.ndarray:
    """Flags -> alarm seconds with a cooldown. `allowed` must be label-free (use alarm_list)."""
    fired, last = [], -10 ** 9
    for s in np.flatnonzero(flag & allowed):
        if s - last > cooldown:
            fired.append(s)
            last = s
    return np.array(fired, int)


def monitored(n: int, startup: int = PRIMARY.startup) -> np.ndarray:
    """Seconds in which the alarm policy runs: every second after the startup period. Uses no label."""
    m = np.ones(n, bool)
    m[:startup] = False
    return m


def alarm_list(score: np.ndarray, thr: float, cooldown: int = COOLDOWN_S) -> np.ndarray:
    """The alarm policy: score >= threshold, then the cooldown, over every monitored second.

    It sees only the scores, the threshold and the call length -- never the labels. The label mask (degraded
    episodes, seconds without a label) is applied afterwards, in score_call, and only decides which unmatched
    alarms count as false; it never removes an alarm before the cooldown or resets the cooldown."""
    score = np.asarray(score, float)
    return fire_alarms(score >= thr, monitored(len(score)), cooldown)


def score_call(fired, onsets, valid, h, L=LEAD_MAX_S) -> dict:
    """Score the alarms of one call against its onsets. `fired` comes from alarm_list (label-free); the label
    mask `valid` is used only here.

    Matching is one-to-one: each onset is credited by at most one alarm and each alarm credits at most one
    onset. Onsets are taken in time order and each takes the earliest unused alarm in its window (window_rows:
    corrected = [t-WMAX-1, t-h-1]; exact = row t-h-1 only; v1 = [t-L, t-h]; optimal for equal-width sliding
    windows). Every alarm can be matched, including one in a masked second. lead = t - s (rows);
    delivered_warning_s = t - s - 1 - PROCESSING_S, the time from the moment the alarm can be issued (end of row s
    plus processing) to the start of the onset second (h - 0.083 .. WMAX - 0.083 s under the corrected window).
    Unmatched alarms:
      deg_alarms    in a masked second (inside a degraded episode, until recovery, or a second without a
                    label -- mostly freezes): "alarms during degradation", not false;
      false_alarms  all others; dup_alarms (a subset) sit in the window of an onset another alarm already
                    credited -- the caller may ignore them (variant a) or count them (variant b, default).
    hours = unmasked seconds (the false-alarm denominator); hours_all = all monitored seconds, for the strict
    rate (every unmatched alarm over every monitored hour)."""
    fired = np.asarray(fired, int)
    onsets = np.sort(np.asarray(onsets, int))
    valid = np.asarray(valid, bool)
    used = np.zeros(len(fired), bool)
    leads, onset_leads = [], []
    for t in onsets:
        lo, hi = window_rows(int(t), h, L)
        ok = np.flatnonzero(~used & (fired >= lo) & (fired <= hi))
        if len(ok):
            used[ok[0]] = True
            leads.append(int(t - fired[ok[0]]))
            onset_leads.append(int(t - fired[ok[0]]))
        else:
            onset_leads.append(None)
    m = len(leads)
    masked = ~valid[fired] if len(fired) else np.zeros(0, bool)
    deg = int(np.sum(~used & masked))
    fa = int(np.sum(~used & ~masked))
    dup = 0
    for j, s in enumerate(fired):
        if not used[j] and not masked[j] and any(window_rows(int(t), h, L)[0] <= s <= window_rows(int(t), h, L)[1]
                                                 for t in onsets):
            dup += 1
    dws = [x - 1 - PROCESSING_S for x in leads]
    return dict(events=len(onsets), warned=m, alarms=len(fired), hit_alarms=m, deg_alarms=deg, false_alarms=fa,
                dup_alarms=dup, leads=leads, delivered_warning_s=dws,
                **{f"warned_dw{x}": sum(1 for d in dws if d >= x) for x in DW_SHARES},
                hours=float(valid.sum()) / 3600.0,
                hours_all=float(monitored(len(valid)).sum()) / 3600.0, alarm_times=[int(x) for x in fired],
                onsets=[int(x) for x in onsets], onset_leads=onset_leads)


def false_alarms(p: dict) -> int:
    """False alarms of one score_call part (parts written before the masked-alarm rule: all unmatched)."""
    return p["false_alarms"] if "false_alarms" in p else p["alarms"] - p["hit_alarms"]


def aggregate(parts: list[dict]) -> dict:
    ev = sum(p["events"] for p in parts)
    tp = sum(p["warned"] for p in parts)
    fp = sum(false_alarms(p) for p in parts)
    deg = sum(p.get("deg_alarms", 0) for p in parts)
    fps = sum(p["alarms"] - p["hit_alarms"] for p in parts)            # strict: every unmatched alarm
    dup = sum(p.get("dup_alarms", 0) for p in parts)
    fn = ev - tp
    hrs = sum(p["hours"] for p in parts)
    hrs_all = sum(p.get("hours_all", p["hours"]) for p in parts)
    leads = [x for p in parts for x in p["leads"]]
    dw = [x for p in parts for x in p.get("delivered_warning_s", [])]
    fpi = fp - dup
    return dict(events=ev, warned=tp, false_alarms=fp, deg_alarms=deg, false_alarms_strict=fps,
                dup_alarms=dup, false_alarms_ignoredup=fpi,
                precision=tp / (tp + fp) if (tp + fp) else np.nan,
                precision_ignoredup=tp / (tp + fpi) if (tp + fpi) else np.nan,
                recall=tp / ev if ev else np.nan,
                f1=2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else np.nan,
                fa_per_hour=fp / hrs if hrs else np.nan,
                fa_per_hour_strict=fps / hrs_all if hrs_all else np.nan,
                fa_per_hour_ignoredup=fpi / hrs if hrs else np.nan,
                hours=hrs, hours_all=hrs_all,
                median_lead_s=float(np.median(leads)) if leads else np.nan,
                median_delivered_warning_s=float(np.median(dw)) if dw else np.nan)


def pick_threshold(scores: list[np.ndarray], valids, onsets_l, h) -> float:
    """Choose the alarm threshold on VALIDATION calls only: max event-F1, ties -> fewer false alarms."""
    allv = np.concatenate([s[v] for s, v in zip(scores, valids)])
    if len(allv) == 0:
        return 0.5
    cands = np.unique(np.quantile(allv, np.linspace(0.50, 0.999, 60)))
    best, best_key = None, None
    for thr in cands:
        parts = [score_call(alarm_list(s, thr), o, v, h) for s, v, o in zip(scores, valids, onsets_l)]
        a = aggregate(parts)
        f1 = 0.0 if np.isnan(a["f1"]) else a["f1"]
        key = (f1, -a["fa_per_hour"])
        if best_key is None or key > best_key:
            best, best_key = thr, key
    if best_key is not None and best_key[0] == 0.0:
        return float(np.quantile(allv, 0.99))
    return float(best)


def df_to_tex(df: pd.DataFrame, caption: str, label: str, floatfmt="{:.2f}") -> str:
    cols = list(df.columns)
    def cell(x):
        if isinstance(x, (float, np.floating)):
            return "--" if np.isnan(x) else floatfmt.format(x)
        return str(x).replace("_", r"\_").replace("%", r"\%")
    lines = [r"\begin{table}[h]\centering\fontsize{8.5}{10}\selectfont",
             r"\begin{tabular}{" + "l" * 2 + "r" * (len(cols) - 2) + "}", r"\hline",
             " & ".join(c.replace("_", r"\_") for c in cols) + r" \\ \hline"]
    for _, r in df.iterrows():
        lines.append(" & ".join(cell(r[c]) for c in cols) + r" \\")
    lines += [r"\hline\end{tabular}", rf"\caption{{{caption}}}\label{{{label}}}", r"\end{table}"]
    return "\n".join(lines)


# ================================================================== provenance
def provenance(extra: dict | None = None) -> dict:
    """Everything needed to reproduce a result file: code version, library versions, constants, argv."""
    import dataclasses
    import datetime
    import platform
    import subprocess
    import sys

    def git(*args):
        try:
            r = subprocess.run(["git", *args], capture_output=True, text=True, timeout=15,
                               cwd=Path(__file__).resolve().parent)
            return r.stdout.strip() if r.returncode == 0 else ""
        except Exception:
            return ""

    import sklearn
    out = dict(
        created=datetime.datetime.now().isoformat(timespec="seconds"),
        git_commit=git("rev-parse", "--verify", "HEAD") or "no-commit",
        git_dirty=bool(git("status", "--porcelain")),
        argv=sys.argv, python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__,
        sklearn=sklearn.__version__,
        constants=dict(COOLDOWN_S=COOLDOWN_S, LEAD_MAX_S=LEAD_MAX_S, BURST_GAP_S=BURST_GAP_S,
                       event_definition=dataclasses.asdict(PRIMARY)),
    )
    if extra:
        out.update(extra)
    return redact_paths(out)


HOME_RE = __import__("re").compile(r"(?i)(?<![\w.\-/\\])(?:[a-z]:|/[a-z](?=/))?[/\\]+(?:users|home)[/\\]+"
                                   r"(?![<.~])[^/\\\"'\s,;)]+")


def redact_paths(obj):
    """Replace every home-directory prefix (C:\\Users\\<name>, /c/Users/<name>, /home/<name>, /Users/<name>) by '~'
    in all strings of a nested structure, so no username or local path ends up in a written result file."""
    if isinstance(obj, str):
        return HOME_RE.sub("~", obj)
    if isinstance(obj, dict):
        return {k: redact_paths(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return type(obj)(redact_paths(v) for v in obj)
    return obj


# ================================================================== manifest I/O
def read_manifest(path: str | Path) -> pd.DataFrame:
    """manifest.csv columns: call_id, dataset, app, net_csv, label_path[, group]. Paths are
    relative to the manifest's own folder unless absolute."""
    m = pd.read_csv(path, dtype=str).fillna("")
    need = {"call_id", "dataset", "app", "net_csv", "label_path"}
    if need - set(m.columns):
        raise SystemExit(f"manifest is missing columns: {sorted(need - set(m.columns))}")
    if m["call_id"].duplicated().any():
        raise SystemExit(f"manifest call_ids must be unique; duplicates: {m['call_id'][m['call_id'].duplicated()].tolist()[:5]}")
    if "group" not in m or (m["group"] == "").all():
        m["group"] = m["call_id"]
    m.loc[m["group"] == "", "group"] = m["call_id"]
    base = Path(path).resolve().parent
    for c in ("net_csv", "label_path"):
        m[c] = [p if Path(p).is_absolute() else str((base / p).resolve()) for p in m[c]]
    return m
