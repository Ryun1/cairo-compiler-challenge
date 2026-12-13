"""Review pinned receipts offline. --rebuild additionally requires both release trees."""
import json
import re
import sys

import emit
import run
import translation
from run import HERE, digest
from collections import Counter

sys.path.insert(0, str(HERE.parent / "bytestream"))
import checks


def read(stem):
    return json.loads((HERE / f"{stem}.json").read_text())


def artifacts(data, rebuild):
    sizes = read("artifacts")
    assert data["revisions"] == sizes["revisions"]
    assert data["libraries"]["B"] == sizes["libraries"]
    assert digest(HERE / "target.rs") == sizes["driver"]
    if rebuild:
        assert emit.compile_all() == sizes
    for k, arm in sizes["artifacts"].items():
        for name in ("paths", "typed"):
            receipt = arm[name]
            code = translation.source() if name == "typed" else (HERE / "paths.cairo").read_text()
            assert receipt["source"] == checks.sha(code)
            if name == "typed" and k == "A":
                continue
            for ext in ("sierra", "casm"):
                assert digest(HERE / f"{name}_{k}.{ext}") == receipt[ext]
            casm = (HERE / f"{name}_{k}.casm").read_text()
            assert int(casm.splitlines()[-1].removeprefix("ret; // ")) + 1 == receipt["words"]
    for n, expected in [("paths", [565, 290]), ("typed", [3024, 1633])]:
        assert [sizes["artifacts"][k][n]["words"] for k in "AB"] == expected
    assert sizes["caps"]["upcast"] == sizes["artifacts"]["A"]["paths"]["sierra"]
    assert sizes["caps"]["full"] == sizes["artifacts"]["B"]["paths"]["sierra"]
    typed = [(HERE / f"typed_B.{ext}").read_text() for ext in ("sierra", "casm")]
    proof = emit.replay(*typed)
    assert sizes["proof"] == proof and proof["mutations"] == 4796 and proof["paths"] == 172
    print("Translation", proof)
    sites = (HERE / "paths_B.sierra").read_text()
    bodies = re.split(r"^F\d+:$", sites, flags=re.M)[1:]
    assert len(bodies) == 9
    assert [len(re.findall(r"^(?:\w+_try_from_felt252|u128s_from_felt252)\(", b, re.M))
            for b in bodies] == [0, 0, 1, 1, 1, 1, 1, 0, 0]
    assert [re.findall(r"^downcast<([^>]+)>\(", b, re.M) for b in bodies] == [
        [], ["i128, u32"], [], [], ["u128, u64", "u64, u32"], [], [], [], []]


def main(rebuild):
    if not __debug__:
        raise ValueError("Enable assertions")
    data = read("results")
    changes = run.review(data)
    assert all(y < x for _, _, x, y in changes)
    assert Counter(key for _, key, _, _ in changes) == {
        "steps": 211, "gas": 212, "holes": 202, "builtin.range_check_builtin": 211}
    assert [(data["samples"][k]["contract"]["sierra"], data["samples"][k]["contract"]["bytecode"])
            for k in "AB"] == [(540, 956), (497, 751)]
    for category, count in [("direct", 72), ("success", 86), ("failure", 40)]:
        subset = [row for row in changes if f"::test_{category}_" in row[0]]
        assert len(subset) == 4 * count
        assert all(y < x for _, _, x, y in subset)
    assert not [row for row in changes if row[0].startswith("negative::")]
    pilot = read("pilots")
    for name, pin in pilot["sources"].items():
        assert digest(HERE / name) == pin
    for k, arm in [("base", "A"), ("pre_arithmetic_including_both", "B")]:
        assert pilot["rows"][k]["vm"] == {n: v for n, v in data["samples"][arm]["vm"].items()
                                           if n.startswith("migration::")}
    artifacts(data, rebuild)
    lang = read("language")
    core = read("core")
    assert data["revisions"] == lang["revisions"] == core["revisions"]
    assert lang["source"] == checks.sha(checks.examples.source()) and lang["application"]
    base = lang["samples"][0]["vm"]
    assert len(base) == 146 and sum(k.startswith("cairo_level_tests::") for k in base) == 87
    assert not checks.measure.verify(lang)
    assert not checks.core.review(core)
    checks.lean(HERE / "Casts.lean", 14)


if __name__ == "__main__":
    main("--rebuild" in sys.argv)
