"""Check every Starknet compilation golden against an independent pre-specialization build."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]/"workspace"
STARKNET = Path("crates/cairo-lang-starknet")


def sha(content):
    return hashlib.sha256(content).hexdigest()


def run():
    base,target = WORK/"global",WORK/"targets"
    path = STARKNET/"src/compile_test.rs"
    source = (base/path).read_bytes()
    if source!=(target/path).read_bytes():
        raise ValueError("Changed tests")
    names = re.findall(r'#\[test_case\("([^"]+)"\)\]',source.decode())
    if len(names)!=20:
        raise ValueError("Unexpected fixture count")
    tool = base/"target/release/starknet-compile"
    pin = subprocess.check_output(["git","rev-parse","HEAD"],cwd=base,text=True).strip()
    if pin!="3032f7e9ba1f60f2d5596ffef5c202aac249a392" or subprocess.check_output(["git","status","--porcelain"],cwd=base):
        raise ValueError("Unexpected baseline")
    rows = {}
    for name in names:
        cmd = [tool,"--contract-path","cairo_level_tests::contracts::"+name,"--replace-ids",
               "--allowed-libfuncs-list-name","all","--allow-warnings",STARKNET/"cairo_level_tests"]
        data = subprocess.check_output(cmd,cwd=base,timeout=90)
        stem = name.replace("::","__")
        f = STARKNET/"test_data"/(stem+".contract_class.json")
        expected = (target/f).read_bytes()
        old = (base/f).read_bytes()
        if data!=expected:
            raise ValueError("Unexpected output "+name)
        a,b = json.loads(old),json.loads(data)
        if a["abi"]!=b["abi"]:
            raise ValueError("Changed ABI "+name)
        for group,items in a["entry_points_by_type"].items():
            if [e["selector"] for e in items]!=[e["selector"] for e in b["entry_points_by_type"][group]]:
                raise ValueError("Changed selectors "+name)
        rows[name] = dict(old=sha(old),regenerated=sha(expected),sierra=sha(
            (target/STARKNET/"test_data"/(stem+".sierra")).read_bytes()))
        print(name,old!=expected,flush=True)
    return dict(baseline=pin,binary=sha(tool.read_bytes()),tests=sha(source),classes=rows)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    data = run()
    with args.output.open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")
