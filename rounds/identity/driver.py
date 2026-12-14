"""Link a release test harness using the cairo-test fingerprint graph."""
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "flow"))
from measure import ENV, WORK, digest, parse


def cli(tree, exe, candidate):
    rel = tree / "target/release"
    deps, meta = rel / "deps", rel / ".fingerprint"
    digest_cli = digest(rel / "cairo-test")
    [tool] = [p for p in deps.glob("cairo_test-*") if not p.suffix and digest(p) == digest_cli]
    roots = {"cli":meta / tool.name.replace("_", "-") / "bin-cairo-test.json"}
    command = ["rustc", "--edition=2024", "-O", "-D", "warnings", "-C", "overflow-checks=yes",
               "-L", "dependency="+str(deps)]
    if candidate:
        command.extend(["--cfg", "candidate"])
    libs = {}
    for parent, name in (("cli", "test_runner"), ("test_runner", "test_plugin"),
                         ("test_runner", "starknet"), ("test_runner", "compiler"),
                         ("compiler", "filesystem"), ("compiler", "lowering")):
        lib = f"cairo_lang_{name}"
        [key] = [v for _, n, _, v in json.loads(roots[parent].read_text())["deps"] if n == lib]
        token = key.to_bytes(8, "little").hex()
        [file] = [p for p in meta.glob(f"{lib.replace('_','-')}-*/lib-{lib}") if p.read_text()==token]
        roots[name] = file.with_suffix(".json")
        archive = deps / f"lib{lib}-{file.parent.name.split('-')[-1]}.rlib"
        command.extend(["--extern", f"{lib}={archive}"])
        libs[lib] = digest(archive)
    subprocess.run([*command, HERE/"execute.rs", "-o", exe], cwd=tree, env=ENV,
                   timeout=150, check=True)
    return libs


def counters(text, n, gas):
    if gas:
        return parse(text, n)
    assert "gas usage est." not in text and text.count(" ... ok\n") == n
    rows = parse(text.replace(" ... ok\n", " ... ok (gas usage est.: 0)\n"), n)
    for row in rows.values():
        del row["gas"]
    return rows
