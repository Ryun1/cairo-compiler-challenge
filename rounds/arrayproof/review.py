"""Review pinned receipts offline. --rebuild requires both pinned release trees."""
import sys

import emit
import run
from run import HERE, digest

sys.path.insert(0, str(HERE.parent / "bytestream"))
import checks


def load(file):
    return checks.load(HERE, file)


def artifacts(data, rebuild):
    report = load("artifacts")
    assert data["revisions"] == report["revisions"]
    assert data["libraries"]["B"] == report["libraries"]
    assert digest(HERE / "target.rs") == report["driver"]
    if rebuild:
        assert emit.compile_all() == report
    pins = report["artifacts"]
    for arm, row in pins.items():
        assert row["source"] == digest(HERE / "projection.cairo")
        for ext in ("sierra", "casm"):
            assert digest(HERE / f"projection_{arm}.{ext}") == row[ext]
        casm = (HERE / f"projection_{arm}.casm").read_text()
        assert int(casm.splitlines()[-1].removeprefix("ret; // ")) + 1 == row["words"]
    assert [pins[k]["words"] for k in "AB"] == [648, 44]
    assert report["caps"]["full"] == pins["B"]["sierra"]
    assert report["caps"]["array_snapshot_pop_front"] != pins["B"]["sierra"]
    observed = emit.replay(*[(HERE / f"projection_B.{ext}").read_text() for ext in ("sierra", "casm")])
    assert report["proof"] == observed == dict(words=44, mutations=178, functions=8)
    print("Translation", observed)


def pilots(data):
    pilot = load("pilots")
    for name, pin in pilot["sources"].items():
        assert digest(HERE / name) == pin
    sierra = pilot["sierra"]
    assert sierra["singles"] == sierra["typed"]
    assert sierra["cross"] == sierra["final"]
    assert [sierra[k]["payment"]["array_append"] for k in ("trial", "singles", "reader", "cross")] == [5, 5, 0, 0]
    assert sierra["reader"]["payment"]["class_hash_try_from_felt252"] == 1
    assert all(n == 0 for n in sierra["final"]["payment"].values())
    for category, before, after in (("codec", "castpaths", "final"), ("relay", "before", "final"),
                                    ("preview", "castpaths", "arrayproof")):
        for arm, label in (("A", before), ("B", after)):
            assert pilot["vm"][category][label] == {
                name: row for name, row in data["samples"][arm]["vm"].items()
                if name.startswith(category + "::")}
    assert pilot["vm"]["relay"]["before"] == pilot["vm"]["relay"]["probe"]


def main(rebuild):
    if not __debug__:
        raise ValueError("Enable assertions")
    data = load("results")
    changes = run.review(data)
    assert checks.stats("focused", changes) == {
        "steps": (82, 0), "gas": (82, 0), "holes": (18, 0), "builtin.range_check_builtin": (16, 0)}
    assert [(data["samples"][k]["contract"]["sierra"], data["samples"][k]["contract"]["bytecode"])
            for k in "AB"] == [(681, 1342), (673, 1319)]
    for name in ("hostile", "external", "partial_failure", "merged_lengths", "runtime_position",
                 "rejected", "custom_cursor", "escaping_cursor"):
        assert not any(n.endswith("::" + name) for n, *_ in changes)
    pilots(data)
    artifacts(data, rebuild)
    lang = load("language")
    core = load("core")
    assert data["revisions"] == lang["revisions"] == core["revisions"]
    assert lang["source"] == checks.sha(checks.examples.source()) and lang["application"]
    base = lang["samples"][0]["vm"]
    assert len(base) == 146 and sum(k.startswith("cairo_level_tests::") for k in base) == 87
    prior = HERE.parent / "castpaths"
    assert base == checks.load(prior, "language")["samples"][1]["vm"]
    assert core["abba"][0] == checks.load(prior, "core")["abba"][1]
    changes = checks.measure.verify(lang)
    assert checks.stats("language+application", changes) == {"steps": (11, 0), "gas": (11, 0)}
    assert all(n.startswith("cairo_level_tests::") for n, *_ in changes)
    assert checks.stats("core", checks.core.review(core)) == {
        "steps": (11, 0), "gas": (11, 0), "holes": (2, 0)}
    checks.lean(HERE / "Reads.lean", 10)
    checks.lean(prior / "Casts.lean", 14)


if __name__ == "__main__":
    main("--rebuild" in sys.argv)
