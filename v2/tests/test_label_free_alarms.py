"""Ground truth must never touch the alarm policy: the alarm list of a test call depends only on its scores and the
thresholds (chosen on validation calls), so replacing that call's labels must not change it.

End to end through cv_helpers.score_fold, the function 09/10/11 use (05_cv_eval.run_repeat and
20_lead_impairment.run call the same Q.alarm_list + Q.score_call). A random forest is trained on 8 Meet calls,
thresholds (valF1 and fa20) are chosen on 4 further calls, and the next N_TEST calls are scored. Each test call's
labels are then shuffled (3 seeds) and replaced by a constant 30 fps -- validation labels untouched -- and every
test call's alarm list must stay identical. A source scan also checks that no pipeline script fires alarms with
anything but Q.alarm_list. Needs the real data (manifest.csv or $QOE_MANIFEST); the data test is skipped otherwise.
Run: python -m unittest discover -s tests -v
"""
import os
import re
import sys
import unittest
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import qoe_common as Q  # noqa: E402

MANIFEST = Path(os.environ.get("QOE_MANIFEST", ROOT.parent / "manifest.csv"))   # the shared project manifest

def _data_available(manifest):
    """True only if the manifest exists AND the first call's files exist.
    A manifest copied from another machine points at that machine's disk, so existence of the CSV alone is not enough."""
    import csv
    try:
        with open(manifest, newline="", encoding="utf-8") as f:
            row = next(csv.DictReader(f))
        return Path(row["net_csv"]).exists() and Path(row["label_path"]).exists()
    except (OSError, StopIteration, KeyError):
        return False

SHIFT, H_ = 1, 1          # calibrated label shift, horizon
N_TRAIN, N_VAL, N_TEST = 8, 4, 20
SUPERSEDED = {"01_audit.py", "03_baselines.py"}   # frozen stage-0 scripts, kept to reproduce the frozen results


def entry(c, fps):
    """cv_helpers.load_base: per-call arrays from the labels."""
    on, en, _, bs = Q.detect_events_ext(fps)
    return dict(X=c.X[[k for k in c.X.columns if not k.startswith("rtp_")]].to_numpy(float),
                v=Q.valid_mask_recover(fps, on, en, bs), on=on, n=len(fps), fps=fps)


class SourceUsesLabelFreePolicy(unittest.TestCase):
    def test_no_script_fires_alarms_with_a_label_mask(self):
        bad = []
        for f in sorted(ROOT.glob("*.py")):
            if f.name in SUPERSEDED:
                continue
            for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                if re.search(r"\bfire_alarms\(", line) and not line.lstrip().startswith(("def fire_alarms", "return fire_alarms(score >= thr, monitored(")):
                    bad.append(f"{f.name}:{i}: {line.strip()}")
        self.assertEqual(bad, [], "alarms must come from Q.alarm_list (label-free)")


@unittest.skipUnless(_data_available(MANIFEST), f"real data not available ({MANIFEST})")
class LabelFreeAlarms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import cv_helpers as H
        cls.H = H
        man = Q.read_manifest(MANIFEST)
        man = man[(man.dataset == "in_lab") & (man.app == "meet")].sort_values("call_id")
        calls = []
        for _, row in man.iterrows():
            try:
                c = Q.build_call(row, False, variant="down")
            except Exception:
                continue
            calls.append(c)
            if len(calls) == N_TRAIN + N_VAL + N_TEST:
                break
        cls.calls = {c.call_id: c for c in calls}
        cls.base = {c.call_id: entry(c, Q.shift_labels(c.fps, SHIFT)) for c in calls}
        ids = [c.call_id for c in calls]
        cls.tr, cls.va, cls.te = ids[:N_TRAIN], ids[N_TRAIN:N_TRAIN + N_VAL], ids[N_TRAIN + N_VAL:]
        b = cls.base
        X = np.concatenate([b[c]["X"][b[c]["v"]] for c in cls.tr])
        y = np.concatenate([Q.make_targets(b[c]["n"], b[c]["on"], H_, Q.LEAD_MAX_S)[b[c]["v"]] for c in cls.tr])
        rf = RandomForestClassifier(n_estimators=100, min_samples_leaf=5, class_weight="balanced_subsample",
                                    random_state=0).fit(X, y)
        cls.sc = {c: rf.predict_proba(b[c]["X"])[:, 1] for c in cls.va + cls.te}

    def alarms(self, base):
        res = self.H.score_fold(self.sc, base, self.va, self.te, H_, rules=("valF1", "fa20"))
        return {rule: {c: p["alarm_times"] for c, p in zip(self.te, pl)} for rule, pl in res.items()}

    def test_replaced_labels_leave_alarm_lists_unchanged(self):
        ref = self.alarms(self.base)
        self.assertGreater(sum(len(a) for a in ref["valF1"].values()), 0, "no alarms; the test would prove nothing")
        replacements = {f"shuffled (seed {k})": (lambda f, k=k: np.random.default_rng(k).permutation(f)) for k in range(3)}
        replacements["constant 30 fps"] = lambda f: np.full(len(f), 30.0)
        for name, fn in replacements.items():
            base2 = dict(self.base)
            for c in self.te:                                   # test labels replaced, validation labels kept
                base2[c] = entry(self.calls[c], fn(self.base[c]["fps"]))
            got = self.alarms(base2)
            for rule in ref:
                for c in self.te:
                    with self.subTest(labels=name, rule=rule, call=c):
                        self.assertEqual(got[rule][c], ref[rule][c])


if __name__ == "__main__":
    unittest.main()
