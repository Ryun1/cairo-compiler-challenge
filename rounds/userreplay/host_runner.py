"""Use the Cargo fingerprints of an existing release cairo-test, without Cargo or a rebuild."""

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "joinordercheck"))
from compiled_pair import capture


def resolve(meta, deps, owner, name):
    [ident] = [
        key for _, lib, _, key in json.loads(owner.read_text())["deps"] if lib == name
    ]
    token = ident.to_bytes(8, "little").hex()
    stem = name.replace("_", "-")
    [match] = [p for p in meta.glob(f"{stem}-*/lib-{name}") if p.read_text() == token]
    suffix = match.parent.name.split("-")[-1]
    return match.with_suffix(".json"), deps / f"lib{name}-{suffix}.rlib"


def link(tree, exe):
    rel = tree / "target/release"
    meta = rel / ".fingerprint"
    deps = rel / "deps"
    digest = capture.digest(rel / "cairo-test")
    [binary] = [
        p
        for p in deps.glob("cairo_test-*")
        if not p.suffix and capture.digest(p) == digest
    ]
    source = meta / binary.name.replace("_", "-") / "bin-cairo-test.json"
    runner, lib = resolve(meta, deps, source, "cairo_lang_runner")
    deps_by_name = {"cairo_lang_runner": lib}
    for name in ("cairo_lang_sierra", "starknet_types_core"):
        _, deps_by_name[name] = resolve(meta, deps, runner, name)
    cmd = [
        "rustc",
        "--edition=2024",
        "-O",
        "-C",
        "overflow-checks=yes",
        "-D",
        "warnings",
        "-L",
        "dependency=" + str(deps),
    ]
    for name, path in sorted(deps_by_name.items()):
        cmd.extend(["--extern", name + "=" + str(path)])
    subprocess.run(
        [*cmd, HERE / "runner.rs", "-o", exe],
        cwd=tree,
        env=capture.ENV,
        check=True,
        timeout=180,
    )
    return {
        "base": capture.revision(tree),
        "cli": digest,
        "source": capture.digest(HERE / "runner.rs"),
        "libs": {n: capture.digest(p) for n, p in deps_by_name.items()},
    }
