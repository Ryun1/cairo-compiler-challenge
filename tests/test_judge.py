import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest

from judge import INPUTS, ROOT, canonical_sierra, compare, execution, reviewed_division


def rows(values, key="vm.chain.steps"):
    return [{"arm": arm, "metrics": {key: value}, "artifacts": {}}
            for arm, value in zip("ABBA", values)]


class ReviewTests(unittest.TestCase):
    def test_templates_reject_changed_constraints_or_outputs(self):
        for name in ("gap", "shifted"):
            text = (ROOT / f"assurance/{name}.casm").read_bytes()
            self.assertEqual(reviewed_division(text), name)
            for altered in (text.replace(b"12289", b"12288"), text.replace(b" + 2]", b" + 1]"),
                            text.replace(b"ret;", b"")):
                with self.assertRaises(ValueError):
                    reviewed_division(altered)

    def test_references(self):
        value = bytes(32)
        for _ in range(64):
            value = hashlib.blake2s(value).digest()
        expected = ", ".join(map(hex, struct.unpack("<8I", value)))
        self.assertIn(f"digest == [{expected}]", (INPUTS / "hash.cairo").read_text())
        x = 17
        for _ in range(256):
            x = (x * 65537 + 23) % 12289
        self.assertIn(f"assert!(x == {x});", (INPUTS / "division.cairo").read_text())

    def test_dropped_test(self):
        with self.assertRaises(ValueError):
            execution("test result: ok. 0 passed; 0 failed; 0 ignored; 0 filtered out;", {"check"})

    def test_reject_incomplete_or_divergent_runs(self):
        with self.assertRaises(ValueError):
            compare(rows([1, 2, 2]))
        with self.assertRaises(ValueError):
            compare(rows([1, 2, 3, 1]))
        run = rows([1, 2, 2, 1])
        run[1]["artifacts"]["a"] = "changed"
        with self.assertRaises(ValueError):
            compare(run)

    def test_noise_and_regression(self):
        for values, expected in [([100, 99, 99, 100], "inconclusive"),
                                 ([100, 50, 120, 100], "inconclusive"),
                                 ([100, 90, 90, 100], "improvement"),
                                 ([100, 105, 105, 100], "regression")]:
            key = "front.wall_ms"
            self.assertEqual(compare(rows(values, key))[key]["signal"], expected)
        self.assertEqual(compare(rows([0, 1, 1, 0]))["vm.chain.steps"]["signal"], "regression")

    def test_sierra_renaming_preserves_references(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sierra.json"

            def fingerprint(decl, ref):
                path.write_text(json.dumps({
                    "type_declarations": [{"id": {"id": decl, "debug_name": "u64"}}],
                    "libfunc_declarations": [], "funcs": [],
                    "use": {"id": ref, "debug_name": "u64"},
                }))
                return canonical_sierra(path)

            self.assertEqual(fingerprint(101, 101), fingerprint(203, 203))
            self.assertNotEqual(fingerprint(101, 101), fingerprint(203, 101))
