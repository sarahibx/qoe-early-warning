"""Labels: a steady true frame rate must give a steady label even when the stats samples are jittered, and a
second with no stats sample must be missing (NaN), never 0 fps.

Run: python -m unittest discover -s tests -v
"""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import qoe_common as Q  # noqa: E402

FPS = 30.0


def jittered_counter(rng, n=60, jitter=0.25):
    """Samples nominally 1 s apart with +-jitter; cumulative frames at a constant FPS."""
    dt = 1.0 + rng.uniform(-jitter, jitter, n)
    dt[0] = 0.0
    t = np.cumsum(dt)
    return FPS * t, dt, 0.0, float(t[-1])


class RealSpacingLabels(unittest.TestCase):
    def test_jittered_spacing_gives_steady_fps(self):
        for seed in range(10):
            rng = np.random.default_rng(seed)
            c, dt, t0, t1 = jittered_counter(rng)
            d = dt.copy()
            d[0] = np.nan
            lab = Q.place_on_grid(c, d, t0, t1)
            f = lab["fps"].to_numpy()
            ok = ~np.isnan(f)
            self.assertGreater(ok.mean(), 0.8)
            self.assertTrue(np.allclose(f[ok], FPS, rtol=1e-6), f[ok][:5])
            # the steady label produces no onset
            self.assertEqual(len(Q.detect_events(f)[0]), 0)

    def test_mean_spacing_would_create_spurious_drops(self):
        rng = np.random.default_rng(3)
        c, dt, t0, t1 = jittered_counter(rng, jitter=0.45)
        mean_dt = (t1 - t0) / (len(c) - 1)
        f_mean = np.diff(c) / mean_dt
        self.assertLess(f_mean.min(), 0.7 * FPS)       # the superseded label dips although true fps is constant

    def test_second_without_a_sample_is_nan_not_zero(self):
        # samples at 0,1,2,3,(gap),5,6 s: grid second 4 receives no sample
        ts = np.array([0, 1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12], float)
        c = FPS * ts
        dt = np.diff(ts, prepend=np.nan)
        lab = Q.place_on_grid(c, dt, ts[0], ts[-1])
        f = lab["fps"].to_numpy()
        self.assertTrue(np.isnan(f[4]))
        self.assertFalse(np.any(f[~np.isnan(f)] == 0))
        self.assertTrue(np.allclose(f[[1, 2, 3, 5, 6]], FPS))

    def test_unknown_spacing_is_filled_and_rescaled(self):
        rng = np.random.default_rng(5)
        c, dt, t0, t1 = jittered_counter(rng, jitter=0.1)
        d = dt.copy()
        d[0] = np.nan
        d[10:15] = np.nan                                # spacing unknown for 5 samples
        f = Q.place_on_grid(c, d, t0, t1)["fps"].to_numpy()
        ok = ~np.isnan(f)
        self.assertTrue(np.all(np.abs(f[ok] - FPS) / FPS < 0.3))


if __name__ == "__main__":
    unittest.main()
