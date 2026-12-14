"""Review the exact fixture delta in a Cairo checkout containing both commits."""

import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BEFORE = "929846111cfb9d0155c84fe78bb58f143d1dc73a"
AFTER = "32495addc2f152ca0ffbefdd59b356ecf732e38f"
EXAMPLE = "crates/cairo-lang-starknet/test_data/token_bridge__token_bridge."
HASHES = "crates/cairo-lang-starknet-classes/src/compiled_class_hash_test_data/contracts"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=tree, text=True)


def pair(suffix, parse=json.loads):
    return [parse(git("show", pin + ":" + EXAMPLE + suffix)) for pin in (BEFORE, AFTER)]


def review():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    assert git("rev-parse", AFTER + "~").strip() == BEFORE
    expected = {EXAMPLE + s for s in ("sierra", "contract_class.json", "compiled_contract_class.json")}
    assert set(git("diff", "--name-only", BEFORE, AFTER).splitlines()) == expected | {HASHES}
    assert git("format-patch", "--stdout", "-1", AFTER).split("\n-- \n")[0] == (
        HERE / "example.patch"
    ).read_text().split("\n-- \n")[0]
    x, y = pair("sierra", str)
    assert [s.count("\nu128_eq(") for s in (x, y)] == [2, 0]
    assert [s.count("\nu128_overflowing_sub(") for s in (x, y)] == [2, 2]
    a, b = pair("contract_class.json")
    assert [len(c["sierra_program"]) for c in (a, b)] == [1047, 1037]
    assert {k for k in a.keys() | b.keys() if a[k] != b[k]} == {
        "sierra_program", "sierra_program_debug_info"
    }
    a, b = pair("compiled_contract_class.json")
    assert [len(c["bytecode"]) for c in (a, b)] == [2381, 2359]
    assert a["prime"] == b["prime"] and a["compiler_version"] == b["compiler_version"]
    for k in ("hints", "pythonic_hints"):
        assert len(a[k]) == len(b[k]) == 97
        for (i, v), (j, w) in zip(a[k], b[k], strict=True):
            assert v == w and i - j in (0, 11, 22)
    changes = [i - j for i, j in zip(a["bytecode_segment_lengths"], b["bytecode_segment_lengths"], strict=True)]
    assert changes == [0, 0, 11, 0, 11] + [0] * 24
    left, right = (c["entry_points_by_type"] for c in (a, b))
    assert left.keys() == right.keys() and sum(map(len, left.values())) == 7
    for kind in left:
        for u, v in zip(left[kind], right[kind], strict=True):
            assert u["offset"] - v["offset"] in (0, 11, 22)
            assert u | {"offset": v["offset"]} == v
    print("Token bridge ABI, entry points, builtin lists and 97 hint payloads matched.")


if __name__ == "__main__":
    tree = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[1] / "workspace/bridgefix"
    review()
