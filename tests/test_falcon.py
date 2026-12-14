"""Review logic for Falcon receipts, on synthetic data without a build."""
import copy
import hashlib
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rounds/falcon"))
import falcon

LOCAL = {"falcon.py": "p", "falcon.rs": "r", "vectors.cairo": "v"}
INPUTS = {"pqbench_falcon_512/lib.cairo": "f", "corelib_imports/lib.cairo": "c",
          "falcon_vectors/lib.cairo": "v",
          "cairo_project.toml": hashlib.sha256(falcon.config().encode()).hexdigest()}


def receipt():
    vm = {"falcon_vectors::reject_blake_hint_s1_bit": {"gas": 9, "steps": 3, "holes": 0}}
    for e in ("blake_hint", "shake_hint", "ecdsa"):
        vm["falcon_vectors::baseline_" + e] = {"gas": 100, "steps": 10, "holes": 1}
        vm["falcon_vectors::verify_" + e] = {"gas": 1100, "steps": 60, "holes": 1,
                                             "builtin.range_check": 5}
    rows = [dict(arm=a, statements=1, vm=copy.deepcopy(vm)) for a in "ABBA"]
    return dict(oz=falcon.PIN, corelib=falcon.CORELIB, local=dict(LOCAL), inputs=dict(INPUTS),
                revisions={"A": {"commit": "c"}, "B": {"commit": "c"}}, samples=rows)


@patch("builtins.print")
@patch("falcon.tests", return_value=7)
@patch("falcon.local", return_value=LOCAL)
@patch("falcon.VERIFIER", falcon.verifier(INPUTS))
class FalconReviewTests(unittest.TestCase):
    def test_accept_and_cost(self, *_):
        cost = falcon.review(receipt())
        self.assertEqual(cost["A"]["blake_hint"],
                         {"gas": 1000, "steps": 50, "holes": 0, "builtin.range_check": 5})
        self.assertEqual(cost["A"], cost["B"])

    def test_reject_source_changes(self, *_):
        for key, value in [("pqbench_falcon_512/lib.cairo", "x"), ("falcon_vectors/lib.cairo", "x"),
                           ("cairo_project.toml", "x"), ("pqbench_ntt/lib.cairo", "x")]:
            data = receipt()
            data["inputs"][key] = value
            with self.assertRaises(ValueError):
                falcon.review(data)
        for key in ("oz", "corelib"):
            data = receipt()
            data[key] = "0"
            with self.assertRaises(ValueError):
                falcon.review(data)
        data = receipt()
        data["local"]["falcon.rs"] = "x"
        with self.assertRaises(ValueError):
            falcon.review(data)

    def test_reject_missing_or_unpaired(self, *_):
        data = receipt()
        del data["samples"][1]["vm"]["falcon_vectors::reject_blake_hint_s1_bit"]
        with self.assertRaises(ValueError):
            falcon.review(data)
        data = receipt()
        for row in data["samples"]:
            row["vm"]["falcon_vectors::verify_extra"] = row["vm"].pop("falcon_vectors::reject_blake_hint_s1_bit")
        with self.assertRaises(ValueError):
            falcon.review(data)

    def test_reject_outcome_difference(self, *_):
        # A vector that passes in one arm and not the other leaves different test sets.
        data = receipt()
        for row in data["samples"][1:3]:
            row["vm"]["falcon_vectors::reject_other"] = row["vm"].pop("falcon_vectors::reject_blake_hint_s1_bit")
        with self.assertRaises(ValueError):
            falcon.review(data)

    def test_control_and_stability(self, *_):
        data = receipt()
        for row in data["samples"][1:3]:
            row["vm"]["falcon_vectors::verify_ecdsa"]["steps"] = 59
        with self.assertRaises(ValueError):
            falcon.review(data)
        data["revisions"]["B"] = {"commit": "d"}
        self.assertEqual(falcon.review(data)["B"]["ecdsa"]["steps"], 49)
        data["samples"][3]["vm"]["falcon_vectors::verify_ecdsa"]["gas"] = 1
        with self.assertRaises(ValueError):
            falcon.review(data)

    def test_reject_ecdsa_regression(self, *_):
        data = receipt()
        data["revisions"]["B"] = {"commit": "d"}
        for row in data["samples"][1:3]:
            row["vm"]["falcon_vectors::verify_ecdsa"]["steps"] = 61
        with self.assertRaises(ValueError):
            falcon.review(data)


if __name__ == "__main__":
    unittest.main()
