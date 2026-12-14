"""Compile and reassemble all three dynamic split entry points."""
import json
from pathlib import Path
import re
import subprocess
import sys
from unittest.mock import patch

import paths

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "translation"))
sys.path.insert(0, str(HERE.parent / "runtime128"))
import capture
import wrapper
from capture import ENV, digest


def cell(ref):
    reg, off = ref[1:-1].split(" + ")
    return f"CellRef {{ register: {reg.upper()}, offset: {int(off)} }}"


def record(pc, hint):
    if hint == "[ap + 0] = segments.add()":
        inner = "AllocSegment { dst: " + cell("[ap + 0]") + " }"
    else:
        ref = paths.CELL
        match = re.fullmatch(rf"({ref}) = ({ref}) (<=?) ({ref}|\d+)", hint)
        assert match
        name = "TestLessThan" if match[3] == "<" else "TestLessThanOrEqual"
        right = (f"Deref({cell(match[4])})" if match[4].startswith("[") else
                 "Immediate(BigIntAsHex { value: " + match[4] + " })")
        inner = f"{name} {{ lhs: Deref({cell(match[2])}), rhs: {right}, dst: {cell(match[1])} }}"
    return f"({pc}, [Core(Core({inner}))])"


def check(data, frame=False):
    code = data["casm"]
    program, size = paths.parse(code)
    raw, metadata = [], []
    for pc, (op, inc, hint, span) in program.items():
        assert len(raw) == pc
        part = wrapper.instruction(op + (", ap++" if inc else "") + ";")
        assert len(part) == span
        raw.extend(part)
        if hint is not None:
            metadata.append(record(pc, hint))
    assert raw == data["raw"] and len(raw) == size
    assert "[" + ", ".join(metadata) + "]" == data["metadata"]
    entries = data["entries"]
    if frame:
        assert entries == [0]
        assert re.findall(r"^frame::frame::(\w+)@F(\d+)\(", data["named"], re.M) == [("exact", "0")]
        return paths.exact(code)
    assert len(entries) == 5 and sorted(set(entries)) == entries and entries[0] == 0
    assert all(pc in program for pc in entries)
    named = re.findall(r"^sample::sample::(\w+)@F(\d+)\(", data["named"], re.M)
    assert named == [("head", "0"), ("tail", "1"), ("strict", "2")]
    return paths.verify(code, {n: entries[int(i)] for n, i in named}, data.get("proof"))


def collect(tree, path, name="sample"):
    with patch.object(capture, "HERE", HERE):
        libs = capture.link(tree, path)
    cc, sc = [tree / "target/release" / name for name in ("cairo-compile", "sierra-compile")]
    env = dict(ENV, PRINT_CASM_BYTECODE_OFFSETS="1")
    sierra, casm, named = [path.with_suffix("." + ext) for ext in ("raw", "casm", "sierra")]
    source = HERE / f"{name}.cairo"
    for cmd in ([cc, "-s", source, sierra], [cc, "-s", "-r", source, named], [sc, sierra, casm]):
        subprocess.run(cmd, check=True, cwd=tree, env=env, timeout=180)
    result = subprocess.check_output([path, sierra], text=True, env=env, cwd=tree, timeout=180)
    positions, bytecode, metadata, text = result.split("\n", 3)
    assert text == casm.read_text()
    return dict(libraries=libs, cc=digest(cc), sc=digest(sc), sierra=digest(sierra),
                source=digest(source), entries=json.loads(positions), raw=json.loads(bytecode),
                metadata=metadata, casm=text, named=named.read_text())
