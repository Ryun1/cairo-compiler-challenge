"""Recheck release receipts, guard continuation semantics and actual instruction selection."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

import bench_runtime
from measure import ENV, WORK, revision, verify

HERE = Path(__file__).resolve().parent
A = "4126d91190b77c44152abbc2f437aa4fd0dfb0ed"
B = "9e38028fa587e0ca27f17c281028d4b4e1998f3a"


def load(name, folder=HERE):
    return json.loads((folder / (name+".json")).read_text())


def receipts(folder, baseline, candidate, bench):
    aa = load("control", folder)
    ab = load("one", folder)
    assert ab == load("two", folder)
    assert aa["revisions"]["A"] == aa["revisions"]["B"] == ab["revisions"]["A"]
    assert ab["revisions"]["A"]["commit"] == baseline
    assert ab["revisions"]["B"]["commit"] == candidate
    assert aa["samples"][0] == ab["samples"][0] and not verify(aa)
    for data in (aa, ab):
        bench.review(data)
    shared = load("language", folder)
    assert not verify(shared)
    assert shared["revisions"] == ab["revisions"]
    assert shared["source"] == load("../../language/one")["source"]
    assert len(shared["samples"][0]["vm"]) == 146 and shared["application"]
    assert aa["machine"] == ab["machine"] == shared["machine"]
    return verify(ab)


def selected(name, tree, commit, rebuild):
    text = (HERE / (name+".sierra")).read_text()
    if rebuild:
        root = WORK / tree
        assert revision(root)["commit"] == commit
        cmd = [root / "target/release/cairo-compile", "-s", "-r", HERE / "shapes.cairo"]
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)/"program.sierra"
            subprocess.run([*cmd, target], cwd=root, env=ENV, check=True, timeout=120)
            assert target.read_text() == text
    methods = re.findall(r"^shapes::shapes::.*$", text, re.M)
    assert len(methods) == 3
    for i, entry in enumerate(("rate", "both", "wide")):
        assert methods[i].startswith(f"shapes::shapes::{entry}@F{i}(")
        body = text.split(f"\nF{i}:\n")[1].split(f"\nF{i+1}:\n")[0]
        operations = re.findall(r"^(u\d+_(?:is_zero|safe_divmod|mul_guarantee_verify))\(", body, re.M)
        narrow = name == "runtime" and entry != "wide"
        expected = ["u128_safe_divmod"] if narrow else ["u256_safe_divmod", "u128_mul_guarantee_verify"]
        assert operations == ["u128_is_zero" if narrow else "u256_is_zero"] + expected*(2 if i==1 else 1)
    return methods


def lean(file):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"Evidence.lean"
        path.write_text((HERE.parent/"Elision.lean").read_text()+"\n"+file.read_text())
        report = subprocess.check_output(["lean", "-M", "710", "-DwarningAsError=true", path],
                                         text=True, timeout=120)
        assert "sorryAx" not in report and "_native" not in report
        print(report)
        return report


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    changes = receipts(HERE, A, B, bench_runtime.examples.bench)
    assert len({n for n,k,x,y in changes}) == 11
    assert [(n,k,x,y) for n,k,x,y in changes if y>x] == [("cases::cases::chains","holes",1,81)]
    assert {k:(x,y) for n,k,x,y in changes if n.endswith("::distribute_96")} == {
        "steps":(8568,3873), "builtin.range_check_builtin":(1727,576),
        "holes":(286,190), "gas":(999640,429410)}
    assert selected("static", "elision", A, args.rebuild) == selected(
        "runtime", "elisionrun/runtime", B, args.rebuild)
    assert "Elision.guarded' depends on axioms" in lean(HERE / "Guard.lean")


if __name__ == "__main__":
    main()
