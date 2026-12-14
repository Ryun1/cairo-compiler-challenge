"""Rebuild and validate every CASM instruction of three subspan projections."""

import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from run import ENV, HERE, PINS, TREES, WORK, deployed, digest, pins

# Source-level results for arbitrary well-typed inputs. Values denote input
# cells numbered from the left, None is a zero tag or padding cell. All
# addresses below the return frame are derived from the ABI input width.
RESULTS = {
    "direct": (5, (None, 2, 3)),
    "typed": (6, (None, None, 1, 2, 3, 4)),
    "framed": (6, (None, 1, 2, 3, 4, 5)),
}


def verify(casm):
    """Only permit a push of an input cell, a push of zero or a return."""
    pc = 0
    lines = iter(casm.splitlines())
    for width, want in RESULTS.values():
        actual = []
        while True:
            line = next(lines, "")
            inst, _, pos = line.partition("; // ")
            assert pos == str(pc)
            if inst == "ret":
                pc += 1
                break
            op = re.fullmatch(r"\[ap \+ 0\] = (0|\[fp \+ (-\d+)\]), ap\+\+", inst)
            assert op
            if op[1] == "0":
                actual.append(None)
                pc += 2
            else:
                cell = width + 2 + int(op[2])
                assert 0 <= cell < width
                actual.append(cell)
                pc += 1
        assert tuple(actual) == want
    assert next(lines, None) is None
    return pc


def replay(sierra, casm):
    names = re.findall(r"^projection::projection::(\w+)@F(\d+)\(", sierra, re.M)
    assert names == [(key, str(i)) for i, key in enumerate(RESULTS)]
    assert re.findall(r"^F(\d+):$", sierra, re.M) == list(map(str, range(len(RESULTS))))
    assert not re.search(r"^(?:array_|.*try_from_felt252\(|function_call<)", sierra, re.M)
    words = verify(casm)
    mutations = 0
    for num in re.finditer(r"-?\d+", casm):
        for direction in (-1, 1):
            other = casm[:num.start()] + str(int(num[0]) + direction) + casm[num.end():]
            try:
                verify(other)
            except AssertionError:
                mutations += 1
            else:
                raise ValueError(other)
    return dict(words=words, mutations=mutations, functions=len(names))


def compile_all(write=False):
    report = dict(revisions=pins(), artifacts={})
    assert {k: x["commit"] for k, x in report["revisions"].items()} == PINS
    with TemporaryDirectory(dir=WORK / "elisionrun") as d:
        folder = Path(d)
        src = HERE / "projection.cairo"
        for k, tree in TREES.items():
            cc, sc = [tree / "target/release" / name for name in ("cairo-compile", "sierra-compile")]
            zero = HERE / "zero.cairo"
            dest = folder / "zero.sierra"
            failed = subprocess.run([cc, "-s", zero, dest], cwd=tree, env=ENV,
                                    capture_output=True, text=True, timeout=180)
            assert failed.returncode == 1 and not dest.exists()
            error = failed.stderr.replace(str(HERE), ".")
            assert "error[E2053]" in error
            diagnostic = dict(source=digest(zero), error=error, output=failed.stdout)
            assert report.setdefault("diagnostic", diagnostic) == diagnostic
            stem = f"projection_{k}"
            raw, named, casm = [folder / f"{stem}.{ext}" for ext in ("raw", "sierra", "casm")]
            for cmd in ([cc, "-s", src, raw], [cc, "-s", "-r", src, named], [sc, raw, casm]):
                subprocess.run(cmd, cwd=tree, env=dict(ENV, PRINT_CASM_BYTECODE_OFFSETS="1"),
                               timeout=180, check=True)
            last = re.fullmatch(r"ret; // (\d+)", casm.read_text().splitlines()[-1])
            assert last
            row = dict(source=digest(src), cc=digest(cc), sc=digest(sc), raw=digest(raw),
                       sierra=digest(named), casm=digest(casm), words=int(last[1]) + 1)
            if k == "B":
                report["proof"] = replay(named.read_text(), casm.read_text())
                assert report["proof"]["words"] == row["words"]
            for file in (named, casm):
                pin = HERE / file.name
                if write:
                    with pin.open("xb") as stream:
                        stream.write(file.read_bytes())
                else:
                    assert pin.read_bytes() == file.read_bytes()
            report["artifacts"][k] = row
        original = deployed.DRIVER
        driver = folder / "sidecar"
        try:
            deployed.DRIVER = HERE / "../arrayproof/target.rs"
            report["libraries"] = deployed.link(TREES["B"], driver)
        finally:
            deployed.DRIVER = original
        report["driver"] = digest(HERE / "../arrayproof/target.rs")
        report["caps"] = {}
        for policy in ("full", "array_snapshot_pop_front"):
            path = folder / f"{policy}.sierra"
            path.write_bytes(subprocess.check_output([driver, policy, src],
                                                      cwd=TREES["B"], env=ENV, timeout=180))
            if policy == "full":
                assert path.read_bytes() == (folder / "projection_B.sierra").read_bytes()
            else:
                code = path.read_text()
                assert "array_get<" in code and "array_snapshot_pop_front<" in code
                assert "array_append<" in code and "array_slice<" in code
            report["caps"][policy] = digest(path)
    assert pins() == report["revisions"]
    return report


if __name__ == "__main__":
    assert __debug__
    result = compile_all(write=True)
    print(result["proof"])
    with (HERE / "artifacts.json").open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
