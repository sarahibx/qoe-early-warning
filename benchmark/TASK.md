# Task definition (version 0.1.0)

**Goal.** From the downlink packets of a video call, as a passive network observer sees them (IP/UDP headers, no
payload, no application statistics), raise an alarm before the received video frame rate drops.

## Data

- **Calls.** vcaml in-lab release (Sharma et al., IMC 2023): Google Meet (299 calls, about 38 s each) and Microsoft
  Teams (289 calls, about 56 s each), recorded under emulated network profiles. `prepare.py` downloads the archive
  (SHA-256 `22ab635634fadde232e3ede09705030777c01f9adb554e36f224461b97d4d453`, 200,160,956 bytes), parses it and
  writes the benchmark files. The call set is the paper's main grid: calls with a readable label, an identifiable
  client and parseable RTP headers (so that both observers see the same calls).
- **Second dataset (observation limit only).** The public MMSys 2024 bandwidth-estimation challenge, emulated set:
  600 calls sampled uniformly (numpy seed 2024). List: `v2/results/final/r2_mmsys/r2_mmsys_sample.csv`.
- **Label.** Received video frames per second of the inbound video track (webrtc-internals), on a 1 s grid aligned
  with the packet capture, shifted by +1: the label of row s is the frame rate in the second after row s's packets.
  `labels_<app>.csv` holds the aligned label (NaN = no sample).
- **Features (optional).** `features_<app>.csv.gz`: the 32 IP/UDP features per second of the paper (packet and byte
  counts, sizes, inter-arrival statistics, bursts, silence, and their 3-11 s context). Models may use any function
  of the packets up to the end of row s instead.

## Events

- **Onset** at second t: the label is <= 0.6 x baseline for >= 2 consecutive seconds starting at t. Baseline = the
  median of the last 10 non-degraded labelled seconds (>= 5 needed), and >= 10 fps. The first 10 s of a call are
  ignored.
- **Episode:** from the onset until the label exceeds 0.8 x the onset baseline.
- **Scored seconds:** after the first 10 s, labelled, outside every episode. False alarms are counted, and their rate
  per hour is computed, over scored seconds only.

## Alarms and scoring

- **Alarm policy** (no label used): an alarm at row s when score(s) >= threshold, s >= 10, and no alarm in the
  previous 5 s (cooldown).
- **Credit:** an alarm at row s credits an onset at t if s + h + 1 <= t <= s + 11 (horizon h = 1, 3 or 5 s).
  Matching is one-to-one: onsets in time order, each takes the earliest unused alarm in its window.
- **Delivered warning** = t − s − 1 − 0.083 s (the 0.083 s is the measured feature and inference time per row).
  An onset is **warned >= 3 s** if its crediting alarm delivers at least 3 s of warning.
- An unmatched alarm in a scored second is a **false alarm**; one inside an episode or an unlabelled second is an
  alarm during degradation (not false).

## Thresholds, folds and the primary endpoint

- **Folds.** Five fold assignments per application (`folds.csv`; seeds 2000-2004), grouped by network profile. For
  fold k: test = fold k, validation = fold k + 1 (mod 5), training = the other three.
- **Threshold** per fold, from the validation calls only, for a budget b in {2, 5, 10, 20} false alarms per hour:
  the largest validation recall with FA/h <= b. Candidates are the 0.5-0.99 and 0.991-0.9995 quantiles of the
  scored-second scores, ties to the lower FA/h. If no candidate meets b, every distinct score above the 99th
  percentile is tried. If none meets it, the method issues no alarm in that test fold.
- **Primary endpoint:** the share of onsets warned >= 3 s at 10 FA/h, h = 1. Also reported: recall, realised FA/h,
  median delivered warning.
- **Uncertainty:** five-draw means; 95% percentile intervals from a profile-level bootstrap (each call is its own
  profile within an application; B = 2000, numpy seed 12345, calls sorted by id).

## Score format

CSV with columns `draw, fold, call_id, second, score` (and optionally `horizon`). For fold k of draw r, include the
scores of the model trained without folds k and k + 1, for every second of every call in folds k and k + 1. Scores
must not use labels of those calls.
