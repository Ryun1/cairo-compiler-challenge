import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from challenge import BASE, qualify, verify
from judge import compare


def receipt(timestamp, variant, values):
    samples = [{"arm": arm, "metrics": {"vm.test.steps": value}, "artifacts": {}}
               for arm, value in zip("ABBA", values)]
    return {"scope": "core+scarb", "utc": timestamp, "machine": "host", "judge": {},
            "revisions": {"A": {"commit": BASE}, "B": {"commit": variant}},
            "samples": samples, "metrics": compare(samples), "changed_artifacts": [], "lean": "proof"}


@patch("challenge.identity", return_value={})
@patch("challenge.lean_guard", return_value="proof")
class ReviewTests(unittest.TestCase):
    def test_recompute_summary(self, proof, identity):
        run = receipt(1, "candidate", [1, 2, 2, 1])
        run["metrics"]["vm.test.steps"]["signal"] = "improvement"
        with self.assertRaises(ValueError):
            verify(run)

    def test_hold_regression_and_reject_replay(self, proof, identity):
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.print"):
            paths = [Path(tmp) / str(i) for i in range(3)]
            paths[0].write_text(json.dumps(receipt(0, BASE, [10] * 4)))
            for i in (1, 2):
                paths[i].write_text(json.dumps(receipt(i, "fork", [10, 12, 12, 10])))
            with self.assertRaises(SystemExit):
                qualify(paths)
            with self.assertRaises(ValueError):
                qualify([paths[0], paths[1], paths[1]])
            for i in (1, 2):
                paths[i].write_text(json.dumps(receipt(i, "fork", [10, 8, 8, 10])))
            qualify(paths)
