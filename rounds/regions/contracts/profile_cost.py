"""Profile only our own fresh CLI processes and summarize recursive stacks."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from sample_graph import IDLE, stack_counts

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "relationindex"))
from edits import cycle, link
import staking_setup

ROOT = cycle.WORK / "terminal"
SOURCE = HERE.parents[1] / "flow/staking.rs"
APP = "crates/cairo-lang-starknet/cairo_level_tests"
CASES = {"app": "cairo_lang_test_plugin::compile_test_prepared_db",
         "stake": "cairo_lang_compiler::compile_prepared_db_program"}
ESTIMATE = "cairo_lang_compiler::db::estimate_code_size"


def record(scratch):
    assert not scratch.exists()
    scratch.mkdir()
    staking_setup.verify()
    exe = scratch / "staking"
    link(ROOT, exe, SOURCE)
    for name, cmd in (("app", [ROOT / "target/release/cairo-test", "--starknet",
                               "--print-resource-usage", APP]),
                      ("stake", [exe, staking_setup.ROOT, scratch])):
        with (scratch / (name + ".out")).open("xb") as out, (scratch / (name + ".err")).open("xb") as err:
            process = subprocess.Popen(cmd, cwd=ROOT, env=cycle.ENV, stdout=out, stderr=err)
            subprocess.run(["/usr/bin/sample", str(process.pid), "40", "3", "-file",
                            scratch / (name + ".sample")], cwd=scratch, timeout=100, check=True)
            assert process.wait(timeout=300) == 0


def summarize(path, frame):
    data = {"sample": cycle.digest(path), "total": 0, "active": 0, "compile": 0,
            "inclusive": 0, "nested": 0, "direct": 0, "builder": 0, "emit": 0, "assemble": 0}
    for stack, n in stack_counts(path).items():
        data["total"] += n
        if any(IDLE.search(f) for f in stack):
            continue
        data["active"] += n
        if frame not in stack:
            continue
        data["compile"] += n
        if ESTIMATE not in stack:
            continue
        data["inclusive"] += n
        tail = stack[len(stack) - stack[::-1].index(ESTIMATE):]
        if any("priv_function_with_body_sierra_data" in f or "lowered_body" in f for f in tail):
            data["nested"] += n
            continue
        data["direct"] += n
        if any("RunnableBuilder>::new" in f for f in tail):
            data["builder"] += n
            if any("compile_impl" in f for f in tail):
                data["emit"] += n
        if any("with_dummy_callees" in f for f in tail):
            data["assemble"] += n
    return data


def report(scratch):
    return dict(revision=cycle.revision(ROOT), cli=cycle.digest(ROOT / "target/release/cairo-test"),
                stake=cycle.digest(scratch / "staking"), driver=cycle.digest(SOURCE),
                project=staking_setup.verify(), parser=cycle.digest(HERE / "sample_graph.py"),
                script=cycle.digest(Path(__file__)), app_stdout=cycle.digest(scratch / "app.out"),
                stake_sierra=cycle.digest(scratch / "original.sierra"),
                stake_canonical=cycle.digest(scratch / "program.sierra"),
                samples={case:summarize(scratch / (case+".sample"), frame)
                         for case, frame in CASES.items()})


def check_profile():
    data = json.loads((HERE / "profile.json").read_text())
    meta = json.loads((HERE.parent / "terminal/release/manifest.json").read_text())
    pin = meta["revisions"]["B"]
    assert data["cli"] == pin["binary"]
    assert all(pin[k] == v for k,v in data["revision"].items())
    assert data["script"] == cycle.digest(Path(__file__))
    assert data["parser"] == cycle.digest(HERE / "sample_graph.py")
    assert data["driver"] == cycle.digest(SOURCE)
    for row in data["samples"].values():
        assert 0 < row["emit"] <= row["builder"] < row["direct"]
        assert row["direct"] + row["nested"] == row["inclusive"]
        assert 0 < row["inclusive"] <= row["compile"] <= row["active"] <= row["total"]
        assert 0 < row["assemble"] < row["direct"]
    return data


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    p = argparse.ArgumentParser()
    p.add_argument("--record", type=Path, help="fresh folder on Darwin")
    p.add_argument("--summarize", type=Path)
    args = p.parse_args()
    if args.record:
        record(args.record.absolute())
    data = report(args.record or args.summarize) if args.record or args.summarize else check_profile()
    print(json.dumps(data, indent=2, sort_keys=True))
