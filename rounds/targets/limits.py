"""End-to-end CLI checks for feasible limits, conflicts, both output modes and failure."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from run import TREE, HERE, WORK, CLI, PIN, ENV, revision, digest, sizes, canonical, reference

# name, Sierra limit, CASM limit, expected variant (None means infeasible).
CASES = [
    ("packet_both",402,842,"A"),
    ("packet_both",491,838,"B"),
    ("packet_both",402,838,None),
    ("packet_both",None,837,None),
    ("packet_both",401,None,None),
    ("recur_both",359,716,"A"),
    ("recur_both",None,715,None),
    ("recur_both",358,None,None),
    ("recur_narrow",294,398,"B"),
    ("recur_narrow",294,397,None),
    ("body_narrow",302,409,"B"),
    ("packet_narrow",333,309,"B"),
    ("packet_narrow",332,309,None),
    ("changing_narrow",308,454,"A"),
]


def options(sierra,casm):
    args = []
    if sierra is not None:
        args.extend(["--max-sierra-words",str(sierra)])
    if casm is not None:
        args.extend(["--max-casm-words",str(casm)])
    return args


def review(data):
    if data["compiler"]["commit"]!=PIN or data["script"]!=digest(Path(__file__)):
        raise ValueError("Unexpected compiler or validator")
    raw = reference("sizes")["samples"]
    if len(data["runs"])!=len(CASES):
        raise ValueError("Missing CLI cases")
    for (name,s,c,expected),result in zip(CASES,data["runs"]):
        if result["options"]!=options(s,c) or result["name"]!=name:
            raise ValueError("Wrong options")
        fits = {r["arm"] for r in raw if (s is None or r[name]["sierra"]<=s)
                and (c is None or r[name]["bytecode"]<=c)}
        if expected is None:
            if fits or result["exit"]!=1 or "Neither class fits" not in result["error"] or result["output"]:
                raise ValueError("Accepted infeasible class")
        else:
            if expected not in fits or result["exit"]!=0 or result["output"]!=data["programs"][name][expected]:
                raise ValueError("Failed to select admissible class")
            if result["words"]!=raw["AB".index(expected)][name]["sierra"]:
                raise ValueError("Unexpected program length")
    print(len(CASES),"CLI cases",sum(r["exit"]!=0 for r in data["runs"]),"expected rejections")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    data = dict(compiler=revision(TREE),script=digest(Path(__file__)),programs={},runs=[],
                candidate=digest(CLI),baseline=digest(WORK/"global/target/release/starknet-compile"))
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        (root/"cairo_project.toml").write_text('[crate_roots]\nwidths = "."\n[config.global]\nedition = "2024_07"\n')
        for name,s,c,_ in CASES:
            (root/"lib.cairo").write_text(sizes.sources()[name])
            if name not in data["programs"]:
                data["programs"][name] = {}
                for arm,tree in [("A",WORK/"global"),("B",TREE)]:
                    case = subprocess.check_output([tree/"target/release/starknet-compile",root],
                                                   cwd=tree,env=ENV,timeout=60)
                    data["programs"][name][arm] = canonical(json.loads(case))
            flags = options(s,c)
            out = root/"result.json"
            result = subprocess.run([CLI,*flags,root,out],env=ENV,cwd=TREE,timeout=60,
                                    capture_output=True,text=True)
            obj = json.loads(out.read_text()) if out.exists() else None
            out.unlink(missing_ok=True)
            data["runs"].append(dict(name=name,options=flags,exit=result.returncode,
                                      output=canonical(obj) if obj else None,
                                      words=len(obj["sierra_program"]) if obj else None,
                                      error=result.stderr))
    review(data)
    with args.output.open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")


if __name__=="__main__":
    main()
