"""Cross-check generated arithmetic against Python and both compiler revisions."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import subprocess
import tempfile

from campaign import write
from measure import WORK, ENV, digest, diff, host, parse, revision
from summarize import record


def source(seed):
    rng = random.Random(800000 + seed)
    code = ["use core::num::traits::DivRem;"]
    for i in range(12):
        width = (16,32,64,128)[i%4]
        cap = (1 << width)-1
        kept = rng.choice([k for k in [8,16,32,64] if k<width])
        cut = 1 << kept
        d = rng.choice([2,cut,cut-1,cap,rng.randint(2,cap),min(cap,2**122-1),min(cap,2**122)])
        e = rng.choice([cut,cut+1,rng.randint(2,cap),rng.randint(2,cut-1)])
        value = rng.choice(["q","r"])
        code.append(f"""
#[inline(never)]
fn split_{i}(x: u{width}, first: bool) -> (u{width},u{width},Option<u{kept}>,Option<u{kept}>) {{
    let (q,r) = DivRem::div_rem(x,{d});
    let (a,b) = DivRem::div_rem({value},{e});
    let top = if first {{ a }} else {{ r }};
    (q,r,top.try_into(),b.try_into())
}}
#[test]
fn test_{i}() {{""")
        def cast(n):
            return f"Some({n})" if n<cut else "None"
        for x in [0,1,d-1,d,min(d+1,cap),cap,rng.randint(0,cap),rng.randint(0,cap)]:
            q,r = divmod(x,d)
            a,b = divmod(q if value=="q" else r,e)
            flag = rng.choice([True,False])
            result = f"({q},{r},{cast(a if flag else r)},{cast(b)})"
            code.append(f"    assert!(split_{i}({x},{str(flag).lower()})=={result});")
        code.append("}")
    return "\n".join(code)+"\n"


def review(data):
    if data["generator"]!=digest(Path(__file__)) or data["seeds"]!=256:
        raise ValueError("Changed stress experiment")
    hashes = hashlib.sha256()
    for i in range(data["seeds"]):
        hashes.update(source(i).encode())
    if hashes.hexdigest()!=data["sources"] or data["stats"]["regressed"]+data["stats"]["strict_gains"]>3072:
        raise ValueError("Incomplete comparison")
    print("limb stress",data["stats"])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder",type=Path)
    p.add_argument("output",type=Path)
    args = p.parse_args()
    args.folder.mkdir()
    if args.output.exists():
        raise ValueError("Use a fresh path")
    trees = {"A":WORK/"previous","B":WORK/"diagnostics"}
    tools = {a:t/"target/release/cairo-test" for a,t in trees.items()}
    def pins():
        return {a:dict(**revision(t),binary=digest(tools[a])) for a,t in trees.items()}
    initial = pins()
    path = args.folder/"samples.jsonl"
    stats = Counter()
    hashes = hashlib.sha256()
    with tempfile.TemporaryDirectory(dir=WORK) as tmp, path.open("x") as f:
        src = Path(tmp)/"limbs.cairo"
        for seed in range(256):
            src.write_text(source(seed))
            hashes.update(src.read_bytes())
            vm = {}
            for arm in ("AB" if seed%2==0 else "BA"):
                run = subprocess.run([tools[arm],"--print-resource-usage","-s",src],cwd=trees[arm],
                                     text=True,env=ENV,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                     timeout=180)
                if run.returncode:
                    (args.folder/"failure.cairo").write_text(src.read_text())
                    (args.folder/"failure.log").write_text(run.stdout)
                    run.check_returncode()
                vm[arm] = parse(run.stdout,12)
            record(stats,diff(vm["A"],vm["B"]))
            f.write(json.dumps(dict(seed=seed,source=digest(src),vm=vm),sort_keys=True)+"\n")
            f.flush()
            if seed%16==0:
                print(seed,flush=True)
                if pins()!=initial:
                    raise ValueError("Compiler changed")
    if pins()!=initial:
        raise ValueError("Compiler changed")
    data = dict(machine=host(),revisions=initial,stats=stats,seeds=256,
                generator=digest(Path(__file__)),sources=hashes.hexdigest(),sha256=digest(path))
    review(data)
    write(args.output,data)


if __name__=="__main__":
    main()
