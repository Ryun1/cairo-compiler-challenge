"""Replay the unchanged contract edit client with both release dependency graphs."""
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "snapshots"))
import cycle

ROOTS = {"A": "edgeflow", "B": "relationindex"}
SEEDS = (1, 4, 7, 10, 13)


def read(path):
    return json.loads(path.read_text())


def link(tree, output, driver=cycle.HERE / "client.rs"):
    """Follow Cargo fingerprints from cairo-test, with no benchmark rebuild."""
    release = tree / "target/release"
    deps = release / "deps"
    meta = release / ".fingerprint"
    cli = cycle.digest(release / "cairo-test")
    [owner] = [p for p in deps.glob("cairo_test-*") if not p.suffix and cycle.digest(p) == cli]
    pending = [meta / owner.name.replace("_", "-") / "bin-cairo-test.json"]
    libraries = {}
    required = {"cairo_lang_" + n for n in (
        "compiler", "filesystem", "lowering", "sierra", "sierra_to_casm",
        "sierra_generator", "debug",
        "sierra_type_size", "starknet", "starknet_classes", "test_plugin",
        "test_runner", "utils")} | {"serde_json"}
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
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as temp:
        source = Path(temp) / "client.rs"
        common = json.dumps(str(tree / "tests/benches/common/mod.rs"))
        source.write_text(driver.read_text().replace(
            "mod common;", f"#[path={common}] mod common;"))
        subprocess.run([*cmd, source, "-o", output], check=True, cwd=tree,
                       env=dict(cycle.ENV, CARGO_MANIFEST_DIR=str(tree / "tests")))
    return {k: cycle.digest(v) for k, v in sorted(libraries.items())}


def measure(folder):
    folder.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as temp:
        cycle.FOLDER = Path(temp)
        libs = {k: link(cycle.WORK / name, cycle.FOLDER / name) for k, name in ROOTS.items()}
        data = dict(libs=libs, runners=cycle.pins(ROOTS),
                    cli={k: cycle.digest(cycle.WORK / n / "target/release/cairo-test")
                         for k, n in ROOTS.items()}, source=cycle.digest(Path(__file__)),
                    harness=cycle.digest(cycle.HERE / "cycle.py"))
        with (folder / "manifest.json").open("x") as fp:
            json.dump(data, fp, indent=2, sort_keys=True)
            fp.write("\n")
        for seed in SEEDS:
            cycle.run(folder, ROOTS.copy(), "cycle", 12, seed)


def review(folder, pins):
    meta = read(folder / "manifest.json")
    assert meta["source"] == cycle.digest(Path(__file__))
    assert meta["harness"] == cycle.digest(cycle.HERE / "cycle.py")
    assert set(meta["libs"]["A"]) == set(meta["libs"]["B"])
    for k in ROOTS:
        assert meta["cli"][k] == pins["revisions"][k]["binary"]
        for name in ("commit", "tree", "cargo_lock"):
            assert meta["runners"][k][name] == pins["revisions"][k][name]
    rows = []
    for seed in SEEDS:
        data = read(folder / f"cycle{seed}.json")
        cycle.validate(data)
        assert data["steps"] == 12 and data["seed"] == seed
        assert data["order"] == "ABBA" and not data["control"]
        assert data["pins"] == meta["runners"] and data["machine"] == pins["machine"]
        rows.append(data["samples"])
    for key, get in [("ms", lambda row: median(r[2] for r in row["values"][1:]) / 1e6),
                     ("rss MiB", lambda row: row["rss"] / 2**20)]:
        pairs = [(median([get(a), get(d)]), median([get(b), get(c)])) for a, b, c, d in rows]
        print(key, "cycle medians", pairs)
        print(key, "medians", *(median(x) for x in zip(*pairs)), "wins", sum(a > b for a,b in pairs))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    measure(Path(sys.argv[1]))
