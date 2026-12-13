"""Resolve the exact cairo-test dependency graph for size sidecars.

Derived from ../relationindex/edits.py with additional estimator dependencies.
"""
import json
import subprocess
import tempfile
from pathlib import Path

from profile_cost import HERE, cycle
from edits import read

def link(tree, output, *, meter=False, compact=False, driver=HERE / "client.rs", extra=()):
    """Follow Cargo fingerprints from cairo-test, with no benchmark rebuild."""
    release = tree / "target/release"
    deps = release / "deps"
    meta = release / ".fingerprint"
    cli = cycle.digest(release / "cairo-test")
    [owner] = [p for p in deps.glob("cairo_test-*") if not p.suffix and cycle.digest(p) == cli]
    pending = [meta / owner.name.replace("_", "-") / "bin-cairo-test.json"]
    libraries = {}
    required = {"cairo_lang_" + n for n in (
        "diagnostics", "runnable_utils", "compiler", "filesystem", "lowering", "sierra", "sierra_to_casm",
        "sierra_generator", "debug",
        "sierra_type_size", "starknet", "starknet_classes", "test_plugin",
        "test_runner", "utils")} | {"serde_json","salsa"}
    required.update(extra)
    while pending:
        for _, name, _, value in read(pending.pop())["deps"]:
            if name not in required:
                continue
            key = value.to_bytes(8, "little").hex()
            crate = name if name == "serde_json" else name.replace("_", "-")
            [fp] = [p for p in meta.glob(crate + "-*/lib-" + name) if p.read_text() == key]
            suffix = fp.parent.name.split("-")[-1]
            path = deps / ("lib" + name + "-" + suffix + ".rlib")
            if name in libraries:
                assert libraries[name] == path, (name, path, libraries[name])
            else:
                libraries[name] = path
                pending.append(fp.with_suffix(".json"))
    assert set(libraries) == required, required - set(libraries)
    cmd = ["rustc", "--edition=2024", "-O", "-C", "overflow-checks=yes",
           "-L", "dependency=" + str(deps)]
    for name, path in sorted(libraries.items()):
        cmd.extend(["--extern", name + "=" + str(path)])
    if meter:
        cmd += ["--cfg", "meter"]
    if compact:
        cmd += ["--cfg", "compact"]
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as temp:
        source = Path(temp) / "client.rs"
        common = json.dumps(str(tree / "tests/benches/common/mod.rs"))
        if meter:
            (Path(temp) / "estimates.rs").write_bytes((HERE / "estimates.rs").read_bytes())
        source.write_text(driver.read_text().replace(
            "mod common;", f"#[path={common}] mod common;"))
        subprocess.run([*cmd, source, "-o", output], check=True, cwd=tree,
                       env=dict(cycle.ENV, CARGO_MANIFEST_DIR=str(tree / "tests")))
    return {k: cycle.digest(v) for k, v in sorted(libraries.items())}
