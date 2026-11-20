"""The standalone scorer equals v2 on every in-lab Meet and Teams call: onsets, scored-second masks, alarms, per-call
scoring and validation thresholds (score store, draw 0, all folds and budgets). Skipped without the benchmark data,
the v2 feature cache (QOE_CACHE) or the score store."""
import os
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
V2 = HERE.parent / "v2"
sys.path.insert(0, str(HERE))
from qoe_bench import scoring as S  # noqa: E402

READY = ((HERE / "data" / "folds.csv").exists() and "QOE_CACHE" in os.environ
         and (V2 / "results" / "final" / "scores" / "meet_ipudp_draw0.pkl").exists())


@unittest.skipUnless(READY, "needs benchmark/data, QOE_CACHE and the v2 score store")
class EqualToV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cwd = os.getcwd()
        os.chdir(V2)
        sys.path.insert(0, str(V2))
        import final_common as F
        import qoe_common as Q
        from qoe_bench.data import load_truth
        cls.F, cls.Q = F, Q
        cls.apps = {app: (F.load_base(app)[0], load_truth(app)) for app in ("meet", "teams")}

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls.cwd)

    def test_truth(self):
        for app, (base, truth) in self.apps.items():
            self.assertEqual(set(base), set(truth), app)
            for c, d in base.items():
                np.testing.assert_array_equal(truth[c]["on"], d["on"], err_msg=c)
                np.testing.assert_array_equal(truth[c]["v"], d["v"], err_msg=c)

    def test_alarms_scoring_and_thresholds(self):
        F, Q = self.F, self.Q
        for app, (base, truth) in self.apps.items():
            st = F.load_store(app, draw=0)
            for k, fk in st["folds"].items():
                sc = fk["scores"][("random_forest", 1)]
                for c in fk["te"]:
                    for thr in (0.3, 0.5, fk["thr"][("random_forest", 1)]["fa10"]):
                        a, b = S.alarms(sc[c], thr), Q.alarm_list(sc[c], thr)
                        np.testing.assert_array_equal(a, b)
                        p, q = S.score_call(a, truth[c]["on"], truth[c]["v"], 1), Q.score_call(b, base[c]["on"],
                                                                                               base[c]["v"], 1)
                        for key in ("events", "warned", "alarms", "false_alarms", "warned_dw3", "hours"):
                            self.assertEqual(p[key], q[key], f"{app} {c} {key}")
                va = fk["va"]
                v64 = {c: np.asarray(sc[c], float) for c in va}         # thresholds from the same (stored) scores
                for b in (2, 5, 10, 20):
                    vs, vv, vo = [v64[c] for c in va], [base[c]["v"] for c in va], [base[c]["on"] for c in va]
                    rows = F.cv.val_table(vs, vv, vo, 1, F.cv.cands(vs, vv))
                    met = any(not np.isnan(r[1]) and r[1] <= b for r in rows)
                    ref = F.cv.budget_thr(rows, b) if met else None
                    mine = S.threshold([v64[c] for c in va], [truth[c] for c in va], 1, b)
                    if not met:
                        ref = _extended(v64, base, va, b)
                    self.assertEqual(mine, None if ref is None else float(ref), f"{app} fold {k} budget {b}")


def _extended(sc, base, va, b):
    import importlib.util
    spec = importlib.util.spec_from_file_location("r1", V2 / "54_low_budget.py")
    r1 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(r1)
    return r1.extended_threshold(sc, base, va, 1, b)


if __name__ == "__main__":
    unittest.main()
