"""Compare compiled class artifacts, ABI and selectors without deploying."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from measure import HERE, WORK, ENV, PROJECT, digest, host, revision
from signature import PIN, materialize

CASES = ("counter","counter_blake2s","counter_blake3","storage_maps","erc20","sha256","blake2s")


def local():
    return {k:digest(HERE/k) for k in ("classes.py","classes.rs","signature.py")}


def prepare(repo, root):
    def git(*args):
        return subprocess.check_output(["git",*args],cwd=repo)
    for case in CASES:
        path = root/case
        path.mkdir()
        if case in ("sha256","blake2s"):
            materialize(repo,path)
            continue
        if case=="erc20":
            src = WORK/"base"/PROJECT
            (path/"cairo_project.toml").write_bytes((src/"cairo_project.toml").read_bytes())
            (path/"lib.cairo").write_bytes((src/"contracts/erc20.cairo").read_bytes())
            continue
        name_root = "counter" if case.startswith("counter") else case
        prefix = "contracts/"+name_root+"/src"
        for name in git("ls-tree","-r","--name-only",PIN,"--",prefix).decode().splitlines():
            dest = path/"src"/Path(name).relative_to(prefix)
            dest.parent.mkdir(exist_ok=True,parents=True)
            dest.write_bytes(git("show",PIN+":"+name))
        (path/"cairo_project.toml").write_text(
            f'[crate_roots]\nsdk_{name_root} = "src"\n[config.global]\nedition = "2024_07"\n')
    return {str(p.relative_to(root)):digest(p) for p in root.rglob("*") if p.is_file()}


def review(data):
    if data["jezero"]!=PIN or data["local"]!=local():
        raise ValueError("Changed class experiment")
    a,b,c,d = data["samples"]
    if a!=d or b!=c or a["arm"]!="A" or b["arm"]!="B":
        raise ValueError("Unstable compiled classes")
    for case in CASES:
        old,new = a["classes"][case],b["classes"][case]
        if old["abi"]!=new["abi"] or old["selectors"]!=new["selectors"]:
            raise ValueError("Changed ABI or selectors: "+case)
        if not old["selectors"]["EXTERNAL"] or not old["abi"]:
            raise ValueError("Missing external interface")
        if old["unsupported"]!=new["unsupported"]:
            raise ValueError("Changed compiler compatibility")
        for key in ("sierra","bytecode"):
            x,y = old[key],new[key]
            if min(x,y)<=0:
                raise ValueError("Empty class")
            print(case,key,x,y,round(100*(y/x-1),2))
        print(case,"changed hash",old["compiled_hash"]!=new["compiled_hash"],
              "compatibility error",new["unsupported"])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--repo",type=Path,default=WORK.parents[1]/"starknet-zig")
    p.add_argument("--candidate",required=True)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use new output")
    trees = {"A":WORK/"previous","B":WORK/args.candidate}
    tools = {a:WORK/(t.name+"-classes") for a,t in trees.items()}
    def pins():
        return {a:dict(**revision(t),driver=digest(tools[a])) for a,t in trees.items()}
    data = dict(machine=host(),jezero=PIN,local=local(),revisions=pins(),samples=[])
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        data["inputs"] = prepare(args.repo,Path(tmp))
        for arm in "ABBA":
            classes = {}
            for case in CASES:
                out = subprocess.check_output([tools[arm],case,Path(tmp)/case],
                        text=True,cwd=trees[arm],env=ENV,timeout=300)
                row = json.loads(out)
                row["selectors"] = {k:[e["selector"] for e in v] for k,v in row.pop("entries").items()}
                row["abi"] = hashlib.sha256(json.dumps(row["abi"],sort_keys=True).encode()).hexdigest()
                classes[case] = row
                print(arm,case,row["bytecode"],row["unsupported"],flush=True)
            data["samples"].append(dict(arm=arm,classes=classes))
    if pins()!=data["revisions"]:
        raise ValueError("Changed compiler")
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")
    review(data)


if __name__=="__main__":
    main()
