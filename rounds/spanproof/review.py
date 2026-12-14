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
    assert digest(HERE / "../arrayproof/target.rs") == report["driver"]
    diagnostic = report["diagnostic"]
    assert diagnostic["source"] == digest(HERE / "zero.cairo")
    assert "error[E2053]" in diagnostic["error"] and not diagnostic["output"]
    if rebuild:
        assert emit.compile_all() == report
    pins = report["artifacts"]
    for arm, row in pins.items():
        assert row["source"] == digest(HERE / "projection.cairo")
        for ext in ("sierra", "casm"):
            assert digest(HERE / f"projection_{arm}.{ext}") == row[ext]
        casm = (HERE / f"projection_{arm}.casm").read_text()
        assert int(casm.splitlines()[-1].removeprefix("ret; // ")) + 1 == row["words"]
    assert [pins[k]["words"] for k in "AB"] == [522, 22]
    assert report["caps"]["full"] == pins["B"]["sierra"]
    assert report["caps"]["array_snapshot_pop_front"] == pins["A"]["sierra"]
    observed = emit.replay(*[(HERE / f"projection_B.{ext}").read_text() for ext in ("sierra", "casm")])
    assert report["proof"] == observed == dict(words=22, mutations=96, functions=3)
    print("Translation", observed)


def pilots(data):
    pilot = load("pilots")
    for name, pin in pilot["sources"].items():
        assert digest(HERE / name) == pin
    sierra = pilot["sierra"]
    assert sierra["reader"] == sierra["final"]
    assert not any(sierra["direct"]["direct"].values())
    for fn in ("typed", "framed"):
        assert sierra["direct"][fn]["array_slice"] and sierra["direct"][fn]["function_call"]
        assert not any(sierra["final"][fn].values())
    assert sierra["trial"]["full"]["array_slice"] == 1
    assert sierra["final"]["full"]["array_slice"] == 0
    for fn in ("part", "first", "malformed"):
        assert sierra["trial"][fn] == sierra["final"][fn]
        assert sierra["final"][fn]["array_slice"] == 1
    for category in ("guards", "ledger", "packet", "preview"):
        for arm, label in (("A", "baseline"), ("B", "reader")):
            assert pilot["vm"][category][label] == {
                name: row for name, row in data["samples"][arm]["vm"].items()
                if name.startswith(category + "::")}
        if category != "preview":
            assert pilot["vm"][category]["reader"] == pilot["vm"][category]["final"]
    for category, suffix, counts in (("ledger", "large", [41848, 41848, 24440]),
                                     ("ledger", "large_frame", [47736, 44920, 24696]),
                                     ("packet", "large", [33284, 28420, 17924])):
        name = f"{category}::{category}::{suffix}"
        assert [pilot["vm"][category][k][name]["steps"]
                for k in ("baseline", "direct", "final")] == counts


def main(rebuild):
    if not __debug__:
        raise ValueError("Enable assertions")
    data = load("results")
    changes = run.review(data)
    assert checks.stats("focused", changes) == {
        "steps": (149, 0), "gas": (149, 0), "holes": (17, 0), "builtin.range_check_builtin": (134, 0)}
    assert [(data["samples"][k]["contract"]["sierra"], data["samples"][k]["contract"]["bytecode"])
            for k in "AB"] == [(715, 1460), (687, 1364)]
    rows = data["samples"]["A"]["vm"]
    for outcome, count in (("ok", 42), ("bad", 86)):
        assert sum(n.startswith("grid::grid::" + outcome + "_") for n in rows) == count
    for name in ("hostile", "external", "empty", "consumed_length_on_failure", "short_external",
                 "past_end", "wrong_snapshot", "wrong_window"):
        assert any(n.endswith("::" + name) for n in rows)
        assert not any(n.endswith("::" + name) for n, *_ in changes)
    pilots(data)
    artifacts(data, rebuild)
    lang = load("language")
    core = load("core")
    assert data["revisions"] == lang["revisions"] == core["revisions"]
    assert lang["source"] == checks.sha(checks.examples.source()) and lang["application"]
    base = lang["samples"][0]["vm"]
    assert len(base) == 146 and sum(k.startswith("cairo_level_tests::") for k in base) == 87
    prior = HERE.parent / "persistent"
    assert base == checks.load(prior, "language")["samples"][1]["vm"]
    assert core["abba"][0] == checks.load(prior, "core")["abba"][1]
    assert checks.stats("language+application", checks.measure.verify(lang)) == {}
    assert checks.stats("core", checks.core.review(core)) == {
        "steps": (13, 0), "gas": (13, 0), "holes": (12, 0), "builtin.range_check_builtin": (13, 0)}
    checks.lean(HERE / "Slices.lean", 12)
    checks.lean(prior / "Windows.lean", 9)
    checks.lean(HERE.parent / "arrayproof/Reads.lean", 10)
    checks.lean(HERE.parent / "castpaths/Casts.lean", 14)


if __name__ == "__main__":
    main("--rebuild" in sys.argv)
