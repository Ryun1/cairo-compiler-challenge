"""Negative receipt. Only the reference program went through bytecode replay."""

import importlib.util
import json
import re
import sys
from unittest.mock import patch

import benchmark
import closed
import replay
from benchmark import COUNT, HERE, cases, digest, score, sha256

spec = importlib.util.spec_from_file_location("contiguous", score.HERE / "review.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
PINS = {
    "A": "e7cdd95e74e0a938e307aa14aace31d69890d495",
    "B": "4532157416b1fed9869670589f347c314583d12b",
}


def sources():
    names = (
        "check.py",
        "replay.py",
        "closed.py",
        "Schema.lean",
        "../castchain/Chain.lean",
        "../castchain/image.py",
        "../meterpolicy/receipts.json",
        "rejected.json",
        "rejection.json",
        "emitted-A.json",
        "../castregion/replay.py",
        "../windows/review.py",
        "../windows/source-pins.json",
        "../castregion/results.json",
        "../castregion/core.json",
        "../castregion/language.json",
    )
    return {name: digest(HERE / name) for name in names} | benchmark.sources()


def load(name):
    return json.loads((HERE / (name + ".json")).read_text())


def shape(text):
    pattern = (
        r"^([ui]\d+_try_from_felt252|upcast<[^>]+>|downcast<[^>]+>|u128s_from_felt252|"
        r"array_snapshot_pop_front<[^>]+>|function_call<[^>]+>)\("
    )
    return [
        re.findall(pattern, body, re.MULTILINE)
        for body in re.split(r"^F\d+:$", text, flags=re.MULTILINE)[1:]
    ]


def expected(module):
    name = replay.METHODS[module]
    n = len(cases.CASES[name])
    pops = "array_snapshot_pop_front<felt252>"
    widths = cases.WIDTHS[:n]
    call = (
        f"function_call<user@{module}::{module}::{name.capitalize()}Serde::deserialize>"
    )
    return [
        [call] + [f"downcast<u64, u{w}>" for w in widths],
        [pops, "u64_try_from_felt252"] * n,
    ]


def artifacts():
    record = load("emitted-A")
    assert record["revision"]["commit"] == PINS["A"]
    items = record["artifacts"]
    assert items["frames"]["source"] == sha256(cases.frames().encode()).hexdigest()
    assert items["trial"]["source"] == digest(HERE / "trial.cairo")
    for name, row in items.items():
        assert shape(row["named"]) == expected(name)
        with patch.object(base.validate, "verify", replay.verify):
            print("A", name, len(row["words"]), base.mutations(row))
        assert len(replay.verify(row)) == 2
    paths = replay.prove({"A": record})
    for mode in (True, False):
        observed = [
            paths[f"A_{module}_{fn}_{mode}"] for module, fn in replay.METHODS.items()
        ]
        assert observed == [38, 58]
    closed.prove()


def rejection():
    evidence = load("rejection")
    assert evidence["hashes"]["rejected.json"] == digest(HERE / "rejected.json")
    assert "... ok " in evidence["observations"]["a"]
    assert 'Panicked with "977550"' in evidence["observations"]["pilot"]
    assert "974510" in (HERE / "observation.cairo").read_text()
    independent = load("../meterpolicy/receipts")
    assert (
        digest(HERE / "observation.cairo")
        == independent["fixtures"]["observation.cairo"]
    )
    for key, arm in zip("AB", "NO", strict=True):
        assert independent["tools"][arm]["revision"] == PINS[key]
    for name, value in independent["tools"]["O"]["binaries"].items():
        assert evidence["hashes"][name] == value
    assert independent["tests"]["observation"]["O"]["read"]["panic"] == '"977550"'


def focused(rows):
    assert rows["A"]["cold"] == rows["B"]["cold"]
    assert len(rows["A"]["cold"]) == benchmark.CONTROL
    for obs in rows["A"]["cold"].values():
        assert obs["syscall.LibraryCall"] == 1
    cold = rows["A"]["cold_class"]
    assert cold == rows["B"]["cold_class"] and cold["unsupported"] is None
    print("cold class", cold["sierra"], cold["bytecode"])
    for v in rows.values():
        assert base.Counter(n.split("::")[0] for n in v["vm"]) == {
            k: n for k, n in COUNT.items() if k != "observation"
        }
        for name, counters in v["vm"].items():
            assert "gas" in counters
            if name.startswith("feed::"):
                assert counters["syscall.LibraryCall"] == 1
    a, b = [rows[k]["contract"] for k in "AB"]
    assert a["abi"] == b["abi"] and a["abi"]
    assert a["unsupported"] is b["unsupported"] is None

    def selectors(c):
        return {k: [x["selector"] for x in rows] for k, rows in c["entries"].items()}

    assert selectors(a) == selectors(b) and len(selectors(a)["EXTERNAL"]) == 3
    assert a["compiled_hash"] != b["compiled_hash"]
    sizes = [(c["sierra"], c["bytecode"]) for c in (a, b)]
    print("class", sizes)
    observations = list(score.diff(rows["A"]["vm"], rows["B"]["vm"]))
    rc = "builtin.range_check_builtin"
    print(base.stats(observations))
    a, b = (rows[k]["vm"] for k in "AB")
    for n, x in a.items():
        y = b[n]
        tag = n.split("::")[-1]
        if n.startswith("guards::"):
            assert x == y
        if n.startswith("matrix::"):
            name, _index = tag.rsplit("_", 1)
            if name in {"oversize", "allwide", "onefield"}:
                assert x == y
        if tag in ("billed", "disputed"):
            assert x == y
    assert sizes == [(756, 1589), (723, 1476)]
    assert base.stats(observations)[("holes", "higher")] == 14
    for key, x, y in (
        ("steps", 59614, 47838),
        ("gas", 7178870, 5601910),
        (rc, 8324, 6788),
    ):
        assert [r["reader::reader::totals"][key] for r in (a, b)] == [x, y]


if __name__ == "__main__":
    if not __debug__:
        sys.exit("run without -O")
    assert load("source-pins") == sources()
    assert base.load("source-pins") == base.sources()
    rejection()
    focused(load("rejected"))
    if "--reference-proof" in sys.argv:
        artifacts()
    print("HELD: observation changed, no qualification of candidate")
