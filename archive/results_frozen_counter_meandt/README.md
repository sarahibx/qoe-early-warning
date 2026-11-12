# Frozen results: corrected direction, counter labels with MEAN sample spacing (superseded)

Snapshot taken 2026-10-16. Downlink/uplink/both features with the hashed-client direction fix, labels
fps = diff(framesDecoded) / mean sample spacing, calibrated shift 1. The onset sanity check
(onset_sanity.csv) found that dividing by the mean spacing creates spurious onsets when Chrome's stats
samples are late (Meet: 24 of 27 new onsets vanish with the real per-sample spacing), so these results
are superseded by the real-spacing labels. Caches: <cache>_down_meandt, _up_meandt, _both_meandt.
