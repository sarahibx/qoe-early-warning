# A queue model of the one-second lead (W3)

Written 2026-11-20, before any data that tests the predictions was opened. The predictions in section 4 are fixed
here and are not changed after the analysis.

## 1. Setting

A video call sends at rate R through a bottleneck of capacity C1. At time 0 the capacity falls to C2 < C1. Until
its congestion control reacts, the sender keeps sending at about R ≈ C1 (it was using the capacity it had).
Write ρ = C2 / C1 for the drop ratio (ρ = 0.5 is a halving).

## 2. What the network shows first: queuing delay

The bottleneck receives C1 and serves C2, so its backlog grows at C1 − C2 bytes per second. The queuing delay of a
packet arriving at time t is the backlog divided by the service rate:

  d(t) = (C1 − C2) t / C2 = t (1 − ρ) / ρ.

This holds until the sender reacts or the buffer overflows (then packets are lost and the delay stops rising). A
network observer sees the delay rise once d(t) exceeds a detection level d_det (50 ms in R2):

  t_det = d_det ρ / (1 − ρ).

## 3. What the user sees later: the jitter buffer runs out

The receiver plays frames from a jitter buffer that holds some slack S: the margin between the delay the buffer is
set for and the delay frames actually have. Frames start to arrive too late for playback, and the received frame
rate falls, roughly when the added delay exceeds the slack:

  t_S = S ρ / (1 − ρ).

The sender's congestion control (Google Congestion Control in Chrome-based WebRTC) detects the rising delay after a
reaction time and lowers its target rate. How the application then degrades shapes the frame-rate drop. Meet lowers
frame rate and bit rate together; Teams first lowers bytes per frame and resolution and holds the frame rate (S2).
Call this adaptation time a ≥ 0. The model does not predict a; it only adds it.

**Predicted lead** between the delay rise (what the observer sees) and the quality drop (what the user sees):

  Δ = t_S − t_det + a = (S − d_det) ρ / (1 − ρ) + a.

The queue term (S − d_det) ρ / (1 − ρ) is computed with a = 0. It is a lower bound when the application adds
adaptation time. For the drops of R2 (ρ ≤ 0.5 by definition) the queue term is at most S − d_det: 50, 150 and 350 ms
for S = 100, 200 and 400 ms. These three slack values are fixed and are not fitted.

## 4. Predictions (registered)

1. **Larger drops give shorter leads.** Δ rises with ρ, so the rank correlation between ρ and the measured lead is
   positive (MMSys data).
2. **Jitter-buffer delay rises before the frame rate falls.** Before an onset, the receiver's jitter-buffer delay
   per emitted frame leaves its normal range before the received frame rate does (vcaml data).
3. **More slack, more warning.** Onsets whose receiver held more jitter-buffer delay in the 5 s before the onset are
   more often warned at least 3 s ahead (vcaml data).
4. **Right order of magnitude.** The queue term of Δ, at a fixed plausible slack, is of the same order of magnitude
   as the measured median lead of R2 (1.08 s): hundreds of milliseconds to a few seconds (MMSys data).

## 5. What the model leaves out

- Sender rate below C1 before the drop: the queue then builds more slowly. The pre-drop receive rate is used as R in
  a secondary computation.
- Buffer overflow: losses instead of delay. The MMSys traces may hit it in deep drops.
- The jitter buffer adapts its target: the slack is not fixed during a drop.
- Frame-rate drops caused by the sender's own adaptation (Meet lowers the frame rate on purpose), not by late
  frames: these follow the congestion-control reaction, not t_S.
- The MMSys quality score is a predicted video quality (MOS-like), not frame rate. The two datasets' results are kept
  separate.
