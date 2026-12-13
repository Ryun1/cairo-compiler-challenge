"""Interleave ordinary and size-aware compilation. Validate against the two independent builds."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from driver import WORK,TREE,HERE
sys.path.insert(0,str(HERE.parent/"calls"))
import sizes
import classes
from measure import host,revision,digest,ENV

EXE = WORK/"targets-classes"
CLI = TREE/"target/release/starknet-compile"
PIN = "e22a1bb7456cc8a74e1e4ea9244b1e116e3b55a1"


def canonical(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()


def reference(name):
    return json.loads((HERE.parent/"calls"/(name+".json")).read_text())


def expected():
    narrow,wide = {},{}
    for sample,arm in [(0,wide),(1,narrow)]:
        arm.update(reference("classes")["samples"][sample]["classes"])
        for name in sizes.sources():
            arm[name] = normalize(reference("sizes")["samples"][sample][name])
    chosen = dict(wide)
    for name in ["body_narrow","packet_narrow","recur_narrow"]:
        chosen[name] = narrow[name]
    return dict(default=narrow,compact=chosen)


def normalize(row):
    row = dict(row)
    row["abi"] = canonical(row["abi"])
    row["selectors"] = {group:[e["selector"] for e in entries]
                        for group,entries in row.pop("entries").items()}
    return row


def sources():
    files = ["run.py","driver.py","../calls/sizes.py","../flow/classes.rs",
             "../calls/classes.json","../calls/sizes.json"]
    return {name:digest(HERE/name) for name in files}


def review(data):
    if data["revision"]["commit"]!=PIN or data["sources"]!=sources():
        raise ValueError("Wrong revision")
    if data["inputs"]!=reference("classes")["inputs"] or data["fixtures"]!=canonical(sizes.sources()):
        raise ValueError("Different source")
    ref = expected()
    for i,arm in enumerate("ABBA"):
        policy = "compact" if arm=="B" and not data["control"] else "default"
        row = data["samples"][i]
        if row["policy"]!=policy or row["classes"]!=ref[policy]:
            raise ValueError("Unexpected class "+str([name for name in ref[policy]
                             if row["classes"].get(name)!=ref[policy][name]]))
        if set(row["ns"])!=set(ref[policy]) or any(n<=0 for n in row["ns"].values()):
            raise ValueError("Invalid timings")
    a,b,c,d = data["samples"]
    for first,last in [(a,d),(b,c)]:
        if first["programs"]!=last["programs"] or first["classes"]!=last["classes"]:
            raise ValueError("Nondeterministic class")
    if data["control"] and a["programs"]!=b["programs"]:
        raise ValueError("Control drift")
    for name in a["classes"]:
        if name not in ["packet_both","recur_both"] and a["programs"][name]!=b["programs"][name]:
            raise ValueError("Unexpected change in Sierra "+name)
    print("Total milliseconds by arm",*[round(sum(r["ns"].values())/1e6,1) for r in data["samples"]])
    for name in ["packet_both","recur_both","erc20","blake2s","sha256"]:
        print(name,*[round(row["ns"][name]/1e6,1) for row in data["samples"]])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--control",action="store_true")
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Choose a new path")
    pins = lambda: dict(**revision(TREE),driver=digest(EXE),cli=digest(CLI))
    data = dict(machine=host(),revision=pins(),control=args.control,sources=sources(),
                samples=[],fixtures=canonical(sizes.sources()))
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        data["inputs"] = classes.prepare(WORK.parents[1]/"starknet-zig",root)
        for name,code in sizes.sources().items():
            (root/name).mkdir()
            (root/name/"cairo_project.toml").write_text('[crate_roots]\nwidths = "."\n[config.global]\nedition = "2024_07"\n')
            (root/name/"lib.cairo").write_text(code)
        for arm in "ABBA":
            policy = "compact" if arm=="B" and not args.control else "default"
            sample = dict(policy=policy,classes={},ns={},programs={})
            for name in [*classes.CASES,*sizes.sources()]:
                cmd = [EXE,name,root/name,policy]
                row = json.loads(subprocess.check_output(cmd,env=ENV,cwd=TREE,timeout=150))
                sample["ns"][name] = row.pop("ns")
                sample["programs"][name] = canonical(row.pop("program"))
                sample["classes"][name] = normalize(row)
            data["samples"].append(sample)
            print(arm,policy,flush=True)
    if pins()!=data["revision"]:
        raise ValueError("Changed compiler")
    with args.output.open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")
    review(data)


if __name__=="__main__":
    main()
