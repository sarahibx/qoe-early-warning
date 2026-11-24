"""Release checks: result files never record a home directory (and so no username).

The sample paths are assembled from fragments so that this file itself contains no home-directory path
(scrub_paths.py would otherwise rewrite them).
Run: python -m unittest discover -s tests -v
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import qoe_common as Q  # noqa: E402

U, H, NAME, BS = "Users", "home", "someone", "\\"


class RedactPaths(unittest.TestCase):
    def test_home_prefixes_become_tilde(self):
        cases = {f"C:/{U}/{NAME}/Downloads/cache": "~/Downloads/cache",
                 f"C:{BS}{U}{BS}{NAME}{BS}data{BS}x.json": f"~{BS}data{BS}x.json",
                 f'"C:{BS * 2}{U}{BS * 2}{NAME}{BS * 2}x"': f'"~{BS * 2}x"',
                 f"/c/{U}/{NAME}/x": "~/x", f"/{H}/{NAME}/x": "~/x", f"/{U}/{NAME}/x": "~/x"}
        for raw, want in cases.items():
            self.assertEqual(Q.redact_paths(raw), want, raw)

    def test_urls_and_placeholders_are_kept(self):
        for s in (f"https://github.com/{U.lower()}/foo", f"http://a.org/{H}/x", f"C:{BS}{U}{BS}<name>", "~/Downloads"):
            self.assertEqual(Q.redact_paths(s), s)

    def test_provenance_has_no_home_directory(self):
        p = Q.provenance(dict(cache=f"C:/{U}/{NAME}/cache", argv=["x", f"/{H}/{NAME}/y"]))
        self.assertNotIn(NAME, repr(p))


if __name__ == "__main__":
    unittest.main()
