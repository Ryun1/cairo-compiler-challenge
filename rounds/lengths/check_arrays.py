"""Replay actual array write sequences on the two compiler revisions."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"flow"))
import classes
from measure import WORK, ENV, digest, revision


def capture(binaries):
    reports = {}
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        inputs = classes.prepare(WORK.parents[1]/"starknet-zig",root)
        for tree in ("divfusion","matshare"):
            compiler = WORK/tree
            pin = revision(compiler)
            tools = {}
            for tool,source in (("compile","../validation/compile.rs"), ("arrays","arrays.rs")):
                binary = binaries/(tree+"-"+tool)
                if not binary.exists():
                    subprocess.run([sys.executable,HERE.parent/"flow/link.py",compiler,binary,HERE/source],
                                   env=ENV,check=True)
                tools[tool] = binary
            cases = {}
            for case in classes.CASES:
                path = root/(case+".json")
                with path.open("wb") as f:
                    subprocess.run([tools["compile"],case,root/case],cwd=compiler,env=ENV,stdout=f,
                                   check=True,timeout=180)
                cases[case] = json.loads(subprocess.check_output([tools["arrays"],path],timeout=120))
                print(tree,case,cases[case]["stores"],cases[case]["appends"],flush=True)
            assert pin == revision(compiler)
            reports[tree] = dict(revision=pin,cases=cases)
    return dict(inputs=inputs,reports=reports)


def check(data):
    arms = json.loads((HERE/"classes.json").read_text())
    assert arms["inputs"] == data["inputs"]
    arrays = []
    for i,tree in enumerate(("divfusion","matshare")):
        rev = data["reports"][tree]["revision"]
        arm = ("A","B")[i]
        assert all(arms["revisions"][arm][k] == v for k,v in rev.items())
        cases = data["reports"][tree]["cases"]
        assert set(cases) == set(classes.CASES)
        for name,record in cases.items():
            assert arms["samples"][i]["classes"][name]["compiled_hash"] == record["hash"]
            if name != "sha256":
                assert record == data["reports"]["divfusion"]["cases"][name]
        sha = cases["sha256"]
        assert sha["appends"] == 95 and sha["stores"] == [5798,5785][i]
        group, = [g for g in sha["groups"] if sum(s["op"]=="array_append" for s in g)==15]
        pc = group[0]["pc"]
        assert pc == 11121
        words = []
        for row in group:
            assert row["pc"] == pc+len(words)
            assert row["delta"] == int(row["op"]=="store_temp")
            words.extend(map(int,row["words"]))
        assert len(words) == [45,19][i]
        arrays.append(words)
    lines = [(HERE/"Materialize.lean").read_text(),"namespace Materialize"]
    expected = [(16,1<<31)] + [(i,0) for i in range(17,31)]
    lines.append(f"def expected : List (Nat × Nat) := {expected}")
    lines.append(f"def before : List Nat := {arrays[0]}")
    lines.append(f"def after : List Nat := {arrays[1]}")
    lines.append("theorem checked : agrees before after expected = true := by decide +kernel")
    lines.append("#print axioms checked")
    for i in range(len(arrays[1])):
        changed = arrays[1].copy()
        changed[i] ^= 1
        lines.append(f"example : agrees before {changed} expected = false := by decide +kernel")
    lines.append("end Materialize")
    source = "\n".join(lines)+"\n"
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp)/"Arrays.lean"
        file.write_text(source)
        output = subprocess.run(["lean","-j2","-DwarningAsError=true",file],capture_output=True,
                                text=True,timeout=120)
        if output.returncode or "sorryAx" in output.stdout or "_native" in output.stdout:
            raise ValueError((output.stderr+output.stdout)[:1500])
        for t in ("same","saves","equivalent","checked"):
            assert f"Materialize.{t}'" in output.stdout
    return dict(source=hashlib.sha256(source.encode()).hexdigest(),proof=output.stdout)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--capture",type=Path)
    p.add_argument("--rebuild",action="store_true")
    args = p.parse_args()
    local = {k:digest(HERE/k) for k in ("Materialize.lean","arrays.rs","check_arrays.py",
                                        "../validation/compile.rs","classes.json")}
    if args.capture or args.rebuild:
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            fresh = capture(Path(tmp))
    if args.capture:
        result = dict(data=fresh,proof=check(fresh),local=local)
        with args.capture.open("x") as f:
            json.dump(result,f,sort_keys=True,separators=(",",":"))
            f.write("\n")
    else:
        result = json.loads((HERE/"receipt.json").read_text())
        assert result["local"] == local
        if args.rebuild:
            assert result["data"] == fresh
        assert check(result["data"]) == result["proof"]
    print(result["proof"])
