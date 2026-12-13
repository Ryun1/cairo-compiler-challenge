"""Checks for the supplementary scalar workload and receipt verifier."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rounds/incremental"))
from review import load, rows
from scale import generate
from translate import decode


class ScalarReviewTests(unittest.TestCase):
    def test_tree_shape_and_values(self):
        # Two pairs of identical ((17+1)*23, (17+2)*23) leaves.
        self.assertIn(str(((18 + 19) * 23) ** 2), generate(2, 4))
        for period, size in [(0, 4), (5, 4), (1, 3)]:
            with self.assertRaises(ValueError):
                generate(period, size)

    def test_instruction_subset(self):
        self.assertEqual(decode("[ap + 0] = [ap + -3] * [fp + -4], ap++;"),
                         ".bin .times (.back 2) .x")
        for line in ["ret; ret;", "jmp rel 0;", "[ap + 0] = [ap + 0], ap++;",
                     "[ap + 0] = [fp + -3] / [fp + -4], ap++;"]:
            with self.assertRaises(ValueError):
                decode(line)

    def test_invalid_receipts(self):
        reference = load("one")
        scale = load("scale")
        for change in ("order", "build", "counter"):
            altered = copy.deepcopy(scale)
            if change == "order":
                altered["samples"].pop()
            elif change == "build":
                altered["revisions"]["B"]["executables"]["cairo-test"] = "other"
            else:
                altered["samples"][1]["vm"]["vm.period_1.steps"] += 1
            with self.assertRaises(ValueError):
                rows(altered, reference)
