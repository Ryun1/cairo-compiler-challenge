"""Regression checks for flow-sensitive translation and performance evidence."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rounds/flow"))
from branches import decode, encode
from campaign import generated, preference, proposals, rank
from measure import diff, parse, verify


class FlowTests(unittest.TestCase):
    def test_reject_unsafe_selection(self):
        old = dict(statements=50, vm={"a": {"steps": 30}, "b": {"steps": 1}})
        new = dict(statements=49, vm={"a": {"steps": 10}, "b": {"steps": 2}})
        self.assertIsNone(preference(rank(old, new)))
        new["vm"]["b"]["steps"] = 1
        self.assertEqual(preference(rank(old, new)), (20, 0, 1))
        new["statements"] = 51
        self.assertIsNone(preference(rank(old, new)))

    def test_unequal_effects_or_tests(self):
        with self.assertRaises(ValueError):
            list(diff({"pay": {"syscall.StorageWrite": 1}}, {"pay": {}}))
        with self.assertRaises(ValueError):
            list(diff({"pay": {}}, {}))
        with self.assertRaises(ValueError):
            parse("test result: ok. 1 passed; 0 failed; 0 ignored; 0 filtered out;", 1)
        with self.assertRaises(ValueError):
            verify({"samples": []})

    def test_generator_and_search(self):
        self.assertEqual(generated(1), generated(1))
        self.assertNotEqual(generated(1), generated(2))
        seq = proposals()
        values = [next(seq)]
        for _ in range(511):
            values.append(seq.send(180))
        self.assertEqual(sorted(values), list(range(1, 513)))
        with self.assertRaises(StopIteration):
            seq.send(180)

    def test_fail_closed_instruction_set(self):
        self.assertEqual(decode("[ap + 0] = [ap + -1], ap++;"), ".back 0")
        with self.assertRaises(ValueError):
            decode("[ap + 0] = [fp + -2], ap++;")
        with self.assertRaises(ValueError):
            encode("amount", ["jmp rel 8 if [fp + -3] != 0;", "ret;"])

    def test_mixed_results_are_not_strict_gains(self):
        from collections import Counter
        from summarize import ranges, record
        stats = Counter()
        record(stats, [("map", "gas", 100, 50), ("map", "holes", 3, 4),
                       ("transfer", "gas", 90, 70), ("transfer", "steps", 22, 18)])
        self.assertEqual((stats["regressed"], stats["strict_gains"]), (1, 1))
        self.assertEqual(stats["gas.saved"], 70)
        self.assertEqual(stats["holes.saved"], -1)
        self.assertEqual(ranges([122, 120, 121, 130]), ["120-122", "130"])
        for value in [("v", "steps", 1, 1), ("v", "gas", -1, 0),
                      ("v", "syscall.StorageRead", 2, 1)]:
            with self.assertRaises(ValueError):
                record(Counter(), [value])

    def test_boundaries_and_oracles(self):
        import hashes
        import widths
        import divisor
        self.assertEqual(widths.generate()[1], 62)
        self.assertEqual(hashes.source().count("#[test]"), 257)
        self.assertIn("dynamic(-1,0)", hashes.source())
        self.assertIn("dynamic(0,-1)", hashes.source())
        code, n = divisor.generate()
        self.assertEqual(n, 47)
        self.assertEqual(code.count("assert!("), 746)
        self.assertIn("case_128_10", code)
        self.assertIn(str(2**128-1), code)

    def test_unstable_resource_sample_rejected(self):
        samples = [dict(arm=a, vm={"run": {"steps": 10}}) for a in "ABBA"]
        self.assertEqual(verify(dict(samples=samples)), [])
        samples[2]["vm"]["run"]["steps"] = 9
        with self.assertRaises(ValueError):
            verify(dict(samples=samples))

    def test_aggregate_counts_mixed_case_only_once(self):
        from summary import aggregate
        a = {"save":{"gas":20}, "flat":{"steps":10}, "mixed":{"gas":100,"holes":1}}
        b = {"save":{"gas":10}, "flat":{"steps":10}, "mixed":{"gas":70,"holes":3}}
        row = aggregate(a,b)
        self.assertEqual((row["tests"],row["gains"],row["unchanged"]),(3,1,1))
        self.assertEqual(row["regressions"],["mixed"])
        self.assertEqual((row["baseline"]["gas"],row["candidate"]["gas"]),(120,80))

    def test_pinned_contract_interfaces(self):
        import copy
        import io
        import json
        import classes
        from contextlib import redirect_stdout
        data = json.loads((classes.HERE / "budget-classes.json").read_text())
        with redirect_stdout(io.StringIO()):
            classes.review(data)
            for key,new in [("abi","forged"),("selectors",{}),("unsupported","unknown")]:
                bad = copy.deepcopy(data)
                for sample in bad["samples"][1:3]:
                    sample["classes"]["counter"][key] = new
                with self.assertRaises(ValueError):
                    classes.review(bad)

    def test_stress_oracle_and_replay(self):
        import json
        import limb_stress
        import replay_limbs
        text = limb_stress.source(7)
        self.assertEqual(text.count("assert!("),96)
        self.assertEqual(text.count("#[test]"),12)
        self.assertNotEqual(text,limb_stress.source(8))
        data = json.loads((replay_limbs.HERE / "budget-stress.json").read_text())
        data["changed"] = 1
        with self.assertRaises(ValueError):
            replay_limbs.review(data)

    def test_reject_nonuniform_call_costs(self):
        from scaling import COUNTS, slopes
        data = [dict(gas=10+12*n) for n in COUNTS]
        self.assertEqual(slopes(data), {"gas":12})
        data[1]["gas"] += 1
        with self.assertRaises(ValueError):
            slopes(data)
