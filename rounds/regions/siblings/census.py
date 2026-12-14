"""Real syntax corpus. Compare all child identities and spans under ABBA."""
from pathlib import Path
import hashlib
import subprocess
import sys
import tempfile

from bench import HERE, TREES, cycle, link, read, save, volume, configure, contracts

FILES = ["corelib/src/lib.cairo", "corelib/src/integer.cairo", "corelib/src/test/integer_test.cairo",
         "crates/cairo-lang-starknet/cairo_level_tests/contract_tests.cairo",
         "../flow-staking/staking/workspace/apps/staking/contracts/src/staking/tests/test.cairo"]


def instrument():
    return volume.instrument(HERE/"census.rs", "let _ns = start.elapsed().as_nanos();")


def metadata():
    return dict(script=cycle.digest(Path(__file__)), files=FILES,
                driver=hashlib.sha256(instrument().encode()).hexdigest())


def link_driver(tmp, tree, name):
    source = tmp/"instrumented.rs"
    source.write_text(instrument())
    return link(tree, tmp/name, driver=source,
                extra={"cairo_lang_parser", "cairo_lang_syntax", "cairo_lang_runner", "sha2"})


def run(path):
    data = dict(**metadata(), machine=cycle.host(), revisions=contracts.pin_cli(), libs={},
                binaries={}, samples=[])
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as d:
        tmp = Path(d)
        for k, tree in TREES.items():
            data["libs"][k] = link_driver(tmp, tree, k)
            data["binaries"][k] = cycle.digest(tmp/k)
        for k in "ABBA":
            tree = TREES[k]
            proc = subprocess.run([tmp/k, *FILES], cwd=tree, env=cycle.ENV,
                                  text=True, capture_output=True, timeout=180)
            if proc.returncode:
                raise ValueError(proc.stderr[-1000:])
            stats = []
            for f, allocation, row in zip(FILES, proc.stdout.splitlines(),
                                          proc.stderr.splitlines(), strict=True):
                calls, requested = map(int, allocation.split())
                *fields, digest = row.split()
                edges, nonempty, wide, largest = map(int, fields)
                stats.append(dict(source=cycle.digest(tree/f), edges=edges, nonempty=nonempty,
                                  wide=wide, largest=largest, digest=digest,
                                  calls=calls, requested=requested))
            data["samples"].append(dict(arm=k, stats=stats))
        assert data["revisions"] == contracts.pin_cli()
        assert data["binaries"] == {k:cycle.digest(tmp/k) for k in TREES}
    save(path, data)


def verify(path):
    data=read(path)
    ref=read(path.with_name("parser.json"))
    assert all(data[k] == v for k,v in metadata().items())
    for key in ("machine","libs","revisions"):
        assert data[key] == ref[key]
    rows=data["samples"]
    assert "".join(row["arm"] for row in rows)=="ABBA"
    for i,f in enumerate(FILES):
        base=rows[0]["stats"][i]
        print(f, *(base[k] for k in ("edges","nonempty","wide","largest")))
        for row in rows:
            stats=row["stats"][i]
            assert all(stats[k]==base[k] for k in
                       ("source","edges","nonempty","wide","largest","digest"))
            assert 0 < stats["wide"] < stats["nonempty"] <= stats["edges"]
            assert stats["largest"]>8 and min(stats["calls"],stats["requested"])>0
    for k in ("edges", "nonempty", "wide", "calls", "requested"):
        print(k, volume.reduction(rows, lambda r: sum(s[k] for s in r["stats"])))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    configure()
    path=HERE/"census.json"
    if len(sys.argv)>1:
        path=Path(sys.argv[1])
        run(path)
    verify(path)
