"""Rebuild named Sierra, raw-to-CASM text, backend rollbacks and translation receipts."""
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import run
from run import ENV, HERE, PINS, TREES, WORK, deployed, digest, pins
import translation


def replay(sierra, casm):
    # Check every inferred PC against the disassembler's explicit byte offsets.
    idx = 0
    stripped = []
    for line in casm.splitlines():
        if not line.startswith("%{"):
            line, offset = line.rsplit(" // ", 1)
            assert int(offset) == idx and line.endswith(";")
            idx += translation.words(line[:-1].removesuffix(", ap++"))
        stripped.append(line)
    proof = translation.validate(sierra, "\n".join(stripped), True)
    return dict(**proof, words=idx)


def compile_all(write=False):
    report = dict(revisions=pins(), artifacts={})
    assert {k: x["commit"] for k, x in report["revisions"].items()} == PINS
    with TemporaryDirectory(dir=WORK / "elisionrun") as d:
        folder = Path(d)
        typed = folder / "typed.cairo"
        typed.write_text(translation.source())
        for k, tree in TREES.items():
            cc, sc = [tree / "target/release" / name for name in ("cairo-compile", "sierra-compile")]
            row = dict(cc=digest(cc), sc=digest(sc))
            for src in [HERE / "paths.cairo", typed]:
                stem = f"{src.stem}_{k}"
                raw, named, casm = [folder / f"{stem}.{ext}" for ext in ("raw", "sierra", "casm")]
                for cmd in ([cc, "-s", src, raw], [cc, "-s", "-r", src, named], [sc, raw, casm]):
                    subprocess.run(cmd, cwd=tree, env=dict(ENV, PRINT_CASM_BYTECODE_OFFSETS="1"),
                                   timeout=180, check=True)
                last = re.fullmatch(r"ret; // (\d+)", casm.read_text().splitlines()[-1])
                assert last
                row[src.stem] = dict(source=digest(src), raw=digest(raw), sierra=digest(named),
                                     casm=digest(casm), words=int(last[1]) + 1)
                if src == typed and k == "A":
                    continue
                if src == typed:
                    report["proof"] = replay(named.read_text(), casm.read_text())
                    assert report["proof"]["words"] == row[src.stem]["words"]
                for file in (named, casm):
                    pin = HERE / file.name
                    if write:
                        with pin.open("xb") as stream:
                            stream.write(file.read_bytes())
                    else:
                        assert pin.read_bytes() == file.read_bytes()
            report["artifacts"][k] = row
        # Link to the exact libraries selected by the release cairo-test binary.
        original = deployed.DRIVER
        driver = folder / "sidecar"
        try:
            deployed.DRIVER = HERE / "target.rs"
            report["libraries"] = deployed.link(TREES["B"], driver)
        finally:
            deployed.DRIVER = original
        report["driver"] = digest(HERE / "target.rs")
        report["caps"] = {}
        for policy in ("full", "upcast", "downcast"):
            path = folder / f"{policy}.sierra"
            path.write_bytes(subprocess.check_output([driver, policy, HERE / "paths.cairo"],
                                                      cwd=TREES["B"], env=ENV, timeout=180))
            if policy == "downcast":
                code = path.read_text()
                assert "upcast<i32, i64>(" in code
                assert "downcast<" not in code and "u32_try_from_felt252(" in code
            else:
                assert path.read_bytes() == (folder / f"paths_{'B' if policy == 'full' else 'A'}.sierra").read_bytes()
            report["caps"][policy] = digest(path)
    assert pins() == report["revisions"]
    return report


if __name__ == "__main__":
    assert __debug__
    result = compile_all(write=True)
    print(result)
    with (HERE / "artifacts.json").open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
