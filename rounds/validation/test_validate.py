"""Structural rejection tests independent of the Lean mutation tests."""
import json
import unittest

import validate


class TestValidation(unittest.TestCase):
    def setUp(self):
        receipt = json.loads((validate.HERE/"receipt.json").read_text())
        self.report = receipt["reports"]["sha256"]

    def rejected(self):
        with self.assertRaises(ValueError):
            validate.check([self.report])

    def test_lost_statement(self):
        self.report["rows"].pop()
        self.rejected()

    def test_duplicate(self):
        self.report["rows"][1] = self.report["rows"][0]
        self.rejected()

    def test_missing_use(self):
        self.report["rows"][0][-1] = []
        self.rejected()

    def test_missing_cast(self):
        self.report["casts"].pop()
        self.rejected()

    def test_overlap(self):
        self.report["casts"][0][0] = self.report["rows"][0][0]
        self.rejected()

    def test_non_numeric_words(self):
        self.report["rows"][0][-1][0][-1][0] = "[]"
        self.rejected()

    def test_unsupported_type(self):
        self.report["rows"][0][2][0] = "i64"
        self.rejected()

    def test_bad_immediate(self):
        self.report["rows"][0][3][1] = str(2**128)
        self.rejected()

    def test_unknown_register(self):
        self.report["rows"][0][3][0] = "[pc + 0]"
        self.rejected()

    def test_oversized_offset(self):
        self.report["rows"][0][3][0] = "[ap + -32769]"
        self.rejected()

    def test_out_of_order(self):
        self.report["rows"][0][-1][0][0] = 0
        self.rejected()

    def test_vacuous(self):
        with self.assertRaises(ValueError):
            validate.check([])


if __name__ == "__main__":
    unittest.main()
