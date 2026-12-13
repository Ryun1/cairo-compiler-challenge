"""Validate actual scalar CASM, then compare edit latency and loop costs in ABBA order."""
import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from challenge import BASE, CONFIG, WORK, build, git, host, revision
from judge import digest, execution
from translate import validate

ENV = dict(os.environ, RAYON_NUM_THREADS="1", NO_COLOR="1")


def run(*args, cwd=ROOT):
    return subprocess.check_output(args, text=True, cwd=cwd, env=ENV)


def driver(tree, tmp):
    # Link the very same release rlibs as the unmodified upstream benchmark.
    command = ["cargo", "build", "--locked", "--release", "--message-format=json-render-diagnostics"]
    for tool in ("cairo-compile", "cairo-test", "sierra-compile"):
        command.extend(["-p", tool, "--bin", tool])
    messages = run(*command, "-p", "tests", "--bench", "ls_reexec", cwd=tree)
    args = ["rustc", "--edition=2024", "-O", "-C", "overflow-checks=yes",
            "-L", "dependency=" + str(tree / "target/release/deps")]
    for msg in map(json.loads, messages.splitlines()):
        if msg.get("reason") != "compiler-artifact":
            continue
        name = msg["target"]["name"]
        if msg["profile"]["opt_level"] != "3":
            continue
        if name.startswith("cairo_lang_") or name in ("salsa", "serde_json"):
            for lib in msg["filenames"]:
                if lib.endswith(".rlib"):
                    args.extend(["--extern", name + "=" + lib])
    source = tmp / "edit.rs"
    common = json.dumps(str(tree / "tests/benches/common/mod.rs"))
    source.write_text((HERE / "edit.rs").read_text().replace("mod common;", f"#[path={common}] mod common;"))
    binary = tmp / ("edit-" + tree.name)
    subprocess.run([*args, source, "-o", binary], cwd=tree, check=True,
                   env=dict(ENV, CARGO_MANIFEST_DIR=str(tree / "tests")))
    return binary


def inputs():
    names = ["Optimizer.lean", "edit.rs", "translate.py", "scalars.cairo", "check.py"]
    return {name: digest(HERE / name) for name in names}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Choose a new output path")
    trees = {"A": WORK / "base", "B": WORK / "candidate"}
    if git(trees["A"], "rev-parse", "HEAD") != BASE:
        raise ValueError("Unexpected control")
    pins = inputs()
    tools, revisions, binaries = {}, {}, {}
    with tempfile.TemporaryDirectory(dir=WORK) as scratch:
        tmp = Path(scratch)
        for arm, tree in trees.items():
            tools[arm], revisions[arm] = build(tree, False)
            binaries[arm] = driver(tree, tmp)
            revisions[arm]["driver"] = digest(binaries[arm])
        proof = validate(tools["B"], tmp, run)
        samples = []
        for arm in CONFIG["order"]:
            text = run(tools[arm]["cairo-test"], "-s", "--print-resource-usage", HERE / "scalars.cairo")
            vm = execution(text, {"conversion_loop", "range_rejection", "field_reuse"})
            lines = run(binaries[arm], cwd=trees[arm]).splitlines()
            times = {line.split()[0]: json.loads(line.split(" ", 1)[1]) for line in lines}
            if set(times) != {"contracts/hello_starknet.cairo", "utils.cairo"} or any(
                len(series) != 64 or min(series) <= 0 for series in times.values()
            ):
                raise ValueError("Missing edit measurements")
            print(arm, {k: statistics.median(v) / 1e6 for k, v in times.items()}, flush=True)
            samples.append({"arm": arm, "edit_ns": times, "vm": vm})
        for a, b in [(0, 3), (1, 2)]:
            if samples[a]["vm"] != samples[b]["vm"]:
                raise ValueError("Unstable resource count")
        if inputs() != pins or any(revision(tree)["tree"] != revisions[arm]["tree"]
                                   for arm, tree in trees.items()):
            raise ValueError("Source changed during run")
        with args.output.open("x") as dest:
            json.dump(dict(machine=host(), revisions=revisions, inputs=pins, proof=proof,
                           samples=samples), dest, indent=2, sort_keys=True)
            dest.write("\n")


if __name__ == "__main__":
    main()
