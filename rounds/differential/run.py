"""Write one complete interleaved comparison per seed. A failed seed is never counted."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import graphs
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
from measure import ENV, WORK, digest, host, parse, revision, verify


def checksum(payload):
    return hashlib.sha256(payload).hexdigest()


def run(dest, base, candidate, seeds):
    trees = {"A":WORK/base, "B":WORK/candidate}
    tools = {k:v/"target/release/cairo-test" for k,v in trees.items()}

    def pins():
        return {k:dict(**revision(t), binary=digest(tools[k])) for k,t in trees.items()}

    start = pins()
    meta = dict(machine=host(),revisions=start,generator=digest(HERE/"graphs.py"),seeds=list(seeds))
    dest.mkdir(exist_ok=True)
    manifest = dest/"manifest.json"
    if not manifest.exists():
        with manifest.open("x") as f:
            json.dump(meta,f,sort_keys=True,indent=2)
            f.write("\n")
    if json.loads(manifest.read_text()) != meta:
        raise ValueError("Changed manifest")
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        path = Path(tmp)/"graphs.cairo"
        for seed in seeds:
            code = graphs.source(seed)
            path.write_text(code)
            target = dest/f"{seed}.json"
            if target.exists():
                review(target,seed)
                continue
            samples = []
            for arm in "ABBA":
                proc = subprocess.run([tools[arm],"--print-resource-usage","-s",path],
                                      cwd=trees[arm],text=True,env=ENV,capture_output=True,timeout=180)
                if proc.returncode:
                    print(proc.stderr[-2000:],proc.stdout[-2000:])
                    raise ValueError(f"{seed=} {arm=}")
                samples.append(dict(arm=arm,vm=parse(proc.stdout,64)))
            changes = verify({"samples":samples})
            if pins()!=start or path.read_text()!=code or digest(HERE/"graphs.py")!=meta["generator"]:
                raise ValueError("Compiler or source changed")
            data = dict(seed=seed,source=digest(path),panic=code.count("#[should_panic"),
                        arms="ABBA",baseline=samples[0]["vm"],changes=changes,
                        checksums=[cost_digest(s["vm"]) for s in samples])
            with target.open("x") as f:
                json.dump(data,f,sort_keys=True,separators=(",",":"))
                f.write("\n")
            review(target,seed)
            print(seed,data["panic"],len(changes),flush=True)


def cost_digest(vm):
    return checksum(json.dumps(vm,sort_keys=True).encode())


def review(path,seed):
    data = json.loads(path.read_text())
    code = graphs.source(seed)
    if (data["source"]!=checksum(code.encode()) or data["seed"]!=seed or data["arms"]!="ABBA"
        or data["panic"]!=code.count("#[should_panic")):
        raise ValueError("Changed source")
    a = data["baseline"]
    if set(a)!={f"graphs::graphs::case_{i}" for i in range(64)}:
        raise ValueError("Changed tests")
    b = {k:dict(row) for k,row in a.items()}
    for name,key,x,y in data["changes"]:
        if a[name].get(key,0)!=x or y<0:
            raise ValueError("Inconsistent counters")
        if y==0 and key.startswith("builtin."):
            b[name].pop(key)
        else:
            b[name][key]=y
    samples = [dict(arm=k,vm=v) for k,v in zip("ABBA",[a,b,b,a])]
    changes = [list(c) for c in verify({"samples":samples})]
    if sorted(changes)!=sorted(data["changes"]) or data["checksums"]!=list(map(cost_digest,[a,b,b,a])):
        raise ValueError("Unstable comparison")
    return data


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("dest",type=Path)
    p.add_argument("--baseline",default="previous")
    p.add_argument("--candidate",default="pricing")
    p.add_argument("--count",type=int,default=128)
    args = p.parse_args()
    run(args.dest,args.baseline,args.candidate,range(43980,43980+args.count))
