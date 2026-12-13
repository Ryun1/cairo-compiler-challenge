"""Pass allocation requests, independently from end-to-end CLI timing."""
import hashlib
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile

from edits import HERE, ROOTS, cycle, link, read

sys.path.insert(0, str(HERE.parents[1] / "forwarding"))
import measure_projection as cli


def measure(path):
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as tmp:
        folder = Path(tmp)
        files = {}
        for k, code in cli.sources().items():
            src = folder / (k + ".cairo")
            src.write_text(code)
            files[k] = src
        libs = {k: link(cycle.WORK / tree, folder / k, HERE / "traffic.rs")
                for k, tree in ROOTS.items()}
        roots = {k: cycle.WORK / tree for k, tree in ROOTS.items()}
        def pins():
            return {k: dict(**cycle.revision(root),
                            cli=cycle.digest(root / "target/release/cairo-test"),
                            driver=cycle.digest(folder / k)) for k, root in roots.items()}
        meta = dict(machine=cycle.host(), pins=pins(), libs=libs,
                    sources={k: cycle.digest(p) for k, p in files.items()},
                    driver=cycle.digest(HERE / "traffic.rs"), harness=cycle.digest(Path(__file__)),
                    samples=[])
        for arm in "ABBA":
            out = subprocess.check_output([folder / arm, *files.values()], cwd=roots[arm],
                                          text=True, env=cycle.ENV, timeout=240)
            values = {}
            for line in out.splitlines():
                name, stats = line.split(" ", 1)
                assert name not in values
                src = files[name]
                values[name] = dict(input=cycle.digest(src.with_suffix(".in")),
                                    output=cycle.digest(src.with_suffix(".out")),
                                    stats=json.loads(stats))
                src.with_suffix(".in").unlink()
                src.with_suffix(".out").unlink()
            assert values.keys() == files.keys()
            meta["samples"].append(dict(arm=arm, values=values))
            print(arm, "allocation counts captured", flush=True)
        assert pins() == meta["pins"]
        with path.open("x") as stream:
            json.dump(meta, stream, sort_keys=True, indent=2)
            stream.write("\n")


def review(path, pins, libs):
    meta = read(path)
    assert meta["driver"] == cycle.digest(HERE / "traffic.rs")
    assert meta["harness"] == cycle.digest(Path(__file__))
    assert meta["libs"] == libs
    assert meta["machine"] == pins["machine"]
    for k in ROOTS:
        for key in ("commit", "tree", "cargo_lock"):
            assert meta["pins"][k][key] == pins["revisions"][k][key]
        assert meta["pins"][k]["cli"] == pins["revisions"][k]["binary"]
    rows = meta["samples"]
    assert "".join(row["arm"] for row in rows) == "ABBA"
    assert meta["sources"] == {k: hashlib.sha256(code.encode()).hexdigest()
                               for k, code in cli.sources().items()}
    assert all(row["values"].keys() == meta["sources"].keys() for row in rows)
    for case in cli.sources():
        group = [r["values"][case] for r in rows]
        for key in ("input", "output"):
            assert len({g[key] for g in group}) == 1
        assert len({tuple(r[0] for r in g["stats"]) for g in group}) == 1
        assert all(g["stats"] and all(len(r) == 3 and min(r) > 0 for r in g["stats"])
                   for g in group)
        cells = []
        for column in (1, 2):
            series = [sum(r[column] for r in g["stats"]) for g in group]
            a, b = median([series[0], series[3]]), median(series[1:3])
            cells.append(f"{a:,.0f} → {b:,.0f} ({100*(b/a-1):+.2f}%)")
        print("|", case, "|", len(group[0]["stats"]), "|", " | ".join(cells), "|")


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    measure(Path(sys.argv[1]))
