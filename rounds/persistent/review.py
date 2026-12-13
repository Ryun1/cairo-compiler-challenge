"""Offline checks and optional exact compiler replay, excluding resource timing."""

import json
import sys

import mutations
import release
import run
from run import HERE

sys.path.insert(0, str(HERE.parent / "bytestream"))
import checks


def load(file):
    return checks.load(HERE, file)


def main(rebuild):
    if not __debug__:
        raise ValueError("Enable assertions")
    data = load("results")
    run.show(data)
    for pair in ("AB", "AD", "AC", "BD", "BC", "DC"):
        sequence = "".join(key for key in data["order"][4:] if key in pair)
        assert sequence == (pair + pair[::-1]) * 2
    pilots = {}
    for label in ("initial", "arena", "tails", "combined"):
        rows = [json.loads(line) for line in (HERE / f"{label}.jsonl").read_text().splitlines()]
        assert [row["n"] for row in rows] == [32, 1024, 4096]
        assert all(row["status"] == 0 for row in rows)
        pilots[label] = [row["program"] for row in rows]
    assert all(outputs == pilots["initial"] for outputs in pilots.values())
    report = load("release")
    release.check(report)
    assert report["revisions"] == data["revisions"]
    broad = {k: dict(**{name: data["revisions"][arm][name] for name in ("commit", "tree", "cargo_lock")},
                     binary=data["revisions"][arm]["programs"]["cairo-test"])
             for k, arm in zip("AB", "AC")}
    lang = load("language")
    core = load("core")
    assert broad == lang["revisions"] == core["revisions"]
    assert lang["source"] == checks.sha(checks.examples.source()) and lang["application"]
    base = lang["samples"][0]["vm"]
    assert len(base) == 146 and sum(k.startswith("cairo_level_tests::") for k in base) == 87
    before = HERE.parent / "arrayproof"
    assert base == checks.load(before, "language")["samples"][1]["vm"]
    assert core["abba"][0] == checks.load(before, "core")["abba"][1]
    assert not checks.measure.verify(lang)
    assert not checks.core.review(core)
    checks.lean(HERE / "Windows.lean", 9)
    checks.lean(HERE / "Tail.lean", 4)
    faults = load("mutations")
    assert len(faults) == 17
    assert {k for k, case in faults.items() if not case["failed"]} == {
        "facts", "tail", "equivalent_threshold"}
    if rebuild:
        assert mutations.run(run.TREES["C"]) == faults
        for k, v in run.execute(rebuild=True).items():
            if k not in ("machine", "samples"):
                assert v == data[k], k
        assert release.execute() == report


if __name__ == "__main__":
    main("--rebuild" in sys.argv)
