"""Measure both full Jezero SHRiNCS account suites, with the same source and features."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from measure import ENV, HERE, WORK, digest, host, parse, revision, verify

PIN = "43eb5c4cdb424fe5ca18fadb52fbabe0d2b13aeb"
ROOT = "contracts/shrincs_golf/src"
CONFIG = '[crate_roots]\nsdk_shrincs_golf = "src"\n[config.global]\nedition = "2024_07"\n'
MODES = {"blake2s":20, "sha256":17}


def materialize(repo, out):
    def git(*cmd):
        return subprocess.check_output(["git", *cmd], cwd=repo)
    files = git("ls-tree","-r","--name-only",PIN,"--",ROOT).decode().splitlines()
    if len(files)!=16:
        raise ValueError("Incomplete Jezero source tree")
    (out/"cairo_project.toml").write_text(CONFIG)
    for name in files:
        path = out/"src"/Path(name).relative_to(ROOT)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(git("show", PIN+":"+name))
    return {str(f.relative_to(out)):digest(f) for f in out.rglob("*") if f.is_file()}


def local():
    return {k:digest(HERE/k) for k in ("signature.py","signature.rs")}


def review(data):
    if data["jezero"]!=PIN or data["local"]!=local() or len(data["inputs"])!=17:
        raise ValueError("Unexpected source")
    for mode,count in MODES.items():
        rows = data[mode]
        changes = verify(dict(samples=rows))
        if len(rows[0]["vm"])!=count:
            raise ValueError("Missing tests")
        name, = [n for n in rows[0]["vm"] if "::validate_" in n]
        for row in rows:
            contract = row["vm"][name]
            if contract["syscall.StorageWrite"]!=1 or contract["syscall.StorageRead"]!=1:
                raise ValueError("Expected account validation")
        print(mode,"statements",rows[0]["statements"],rows[1]["statements"])
        print(mode,"validation",rows[0]["vm"][name],rows[1]["vm"][name])
        print(len({n for n,_,_,_ in changes}), "changed of", count)
        for change in changes:
            if change[2]<change[3]:
                print("increase",*change)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("--baseline",default="previous")
    p.add_argument("--candidate",required=True)
    p.add_argument("--repo",type=Path,default=WORK.parents[1]/"starknet-zig")
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use new output")
    trees = {"A":WORK/args.baseline, "B":WORK/args.candidate}
    tools = {a:WORK/(t.name+"-signature") for a,t in trees.items()}
    def pins():
        return {a:dict(**revision(t),driver=digest(tools[a])) for a,t in trees.items()}
    data = dict(machine=host(),jezero=PIN,local=local(),revisions=pins())
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        data["inputs"] = materialize(args.repo, Path(tmp))
        for mode,count in MODES.items():
            data[mode] = []
            for arm in "ABBA":
                out = subprocess.check_output([tools[arm],mode,tmp,"--starknet"],
                        text=True,cwd=trees[arm],env=ENV,timeout=600)
                size = int(re.search(r"^statements (\d+)$",out,re.M).group(1))
                data[mode].append(dict(arm=arm,statements=size,vm=parse(out,count)))
                print(mode,arm,count,flush=True)
    if data["revisions"]!=pins():
        raise ValueError("Changed compiler")
    review(data)
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
