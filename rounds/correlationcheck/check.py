"""Build the pinned Rust search and validate its numeric proposals in Lean."""
import argparse
from collections import Counter
import hashlib
from itertools import product
import json
from pathlib import Path
from random import Random
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
PIN="f23f9cc70fdbdd4ecb5fc77302541bb16705e81d"
SOURCE="crates/cairo-lang-lowering/src/optimizations/proof/"
LEAN=("signed/Signed","drift/Drift","envelope/Envelope","crest/Crest",
      "rebalance/Normalize","correlated/Correlated","correlationcheck/Check","correlationcheck/Read")
SEED=4373881


def digest(b):
    return hashlib.sha256(b).hexdigest()


def run(*cmd,**kw):
    return subprocess.check_output(list(cmd),**kw)


def compile_query(where,tree):
    def fetch(file):
        return run("git","-C",tree,"show",f"{PIN}:{SOURCE}{file}.rs").decode()
    def ty(file,text):
        src=fetch(file)
        i=src.index(text)
        return src[src.rindex("#[derive(",0,i):src.index("\n}",i)+2]
    manifest=fetch("cost")
    i=manifest.index("    pub const SIERRA:")
    source="\n".join((ty("arithmetic","enum Operation {"),ty("signed","struct Signed {"),
        ty("cost","struct OptimizationTarget {"),"impl OptimizationTarget {",
        manifest[i:manifest.index("\n    };",i)+7],"}","type Target = OptimizationTarget;",
        (HERE/"query.rs").read_text()))
    (where/"query.rs").write_text(source)
    (where/"schedule.rs").write_text(fetch("schedule"))
    (where/"correlated.rs").write_text(fetch("correlated"))
    signed=fetch("signed")
    method=signed[signed.index("    pub(crate) fn includes"):].split("\n    }",1)[0]+"\n    }"
    with (where/"query.rs").open("a") as f:
        f.write("\nimpl Signed {\n"+method+"\n}\n")
    run("rustc","-Adead_code","-O","-C","overflow-checks=yes","--edition=2024","query.rs",cwd=where)
    return {k:digest((where/k).read_bytes()) for k in ("query.rs","schedule.rs","correlated.rs")}


def cases(short):
    for rows in product(((1,1),(0,1),(1,2),(0,2)),repeat=4 if short else 7):
        yield 12,[(d,i,1,3) for d,i in rows]
    r=Random(SEED)
    for n in range(128 if short else 32768):
        size=r.choice([3,4,5,6,7,8,16,24,30,31,32,33])
        cap=r.choice((255,65535,2**31-1,2**64-1,2**127-1))
        mx=r.choice((cap,cap//2,cap//(size+1),15))
        bounds={i:(r.choice([0,1,mx]),mx) for i in (1,2,3)}
        seq=[]
        forward=r.randrange(2)
        for j in range(size):
            key=r.choice((1,1,2,2,3,0))
            if key:
                l,h=bounds[key]
            else:
                l=h=r.choice((0,1,mx))
            seq.append((r.randrange(2),key,l,h))
        if n%2:
            # Reserve a sequence, reverse it, then restore. Add nonnegative final entries.
            k=size//3
            piece=[(forward,*t[1:]) for t in seq[:k]]
            seq=piece+[(1-forward,*t[1:]) for t in reversed(piece)]+piece+[(forward,*t[1:]) for t in seq[3*k:]]
        yield cap,seq
    for bad in [(0,1,1,2),(0,0,1,3),(0,1,-1,3),(0,1,2,1)]:
        yield 12,[(1,1,1,3),bad,(1,1,1,3)]


def line(cap,steps):
    return " ".join([str(cap)]+[" ".join(map(str,t)) for t in steps])+"\n"


def collect(where,short):
    buf="".join(line(*e) for e in cases(short)).encode()
    choices=run(where/"query",input=buf)
    rows=choices.decode().splitlines()
    counts=Counter()
    distinct=set()
    broken=set()
    for (cap,xs),row in zip(cases(short),rows,strict=True):
        counts["programs"]+=1
        if row=="-":
            continue
        counts["certified"]+=1
        assert 3<=len(xs)<=32 and xs[0][0]==xs[-1][0]
        a,b=map(int,row.split())
        limits=[(0,0)]*4
        used=set()
        terms=[]
        for d,i,l,h in xs:
            assert 0<=l<=h<=cap and (i or l==h)
            assert 0<=i<=3
            if i:
                assert i not in used or limits[i]==(l,h)
                limits[i]=(l,h)
                used.add(i)
            terms.append((i,(1 if i else l)*(1 if d==xs[0][0] else -1)))
        def wire(low,high,ts):
            return line(cap,[(low,high),*limits[1:],*ts])
        distinct.add(wire(a,b,terms))
        broken.add(wire(a,b+1,terms))
        broken.add(wire(a-1,b,terms))
        # Keep total endpoints plausible, invalidate a prefix or suffix.
        broken.add(wire(a,b,[(0,-1),(0,1),*terms]))
        broken.add(wire(a,b,[*terms,(0,1),(0,-1)]))
        if not short and 1 in used and 2 not in used and limits[1]==(1,3) and terms==[(1,1),(1,-1),(1,1)]:
            limits[2]=(1,3)
            broken.add(wire(a,b,[(1,1),(2,-1),(1,1)]))
    for cap in (3,255,2**127-1):
        broken.add(line(cap,[(1,3),(1,3),(1,3),(0,0),(1,1),(2,-1),(1,1)]))
    counts["unique"]=len(distinct)
    assert distinct and not distinct.intersection(broken)
    counts["negative"]=len(broken)
    payload=("".join(sorted(distinct))+"".join(sorted(broken))).encode()
    (where/"windows").write_bytes(payload)
    return counts,dict(requests=digest(buf),answers=digest(choices),windows=digest(payload))


def replay(tree,short):
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        src="\n".join((HERE.parent/(p+".lean")).read_text() for p in LEAN)
        (folder/"Main.lean").write_text(src)
        hashes=compile_query(folder,tree)
        counts,streams=collect(folder,short)
        print(dict(counts),flush=True)
        stdout=run("lean","-DwarningAsError=true","--run",folder/"Main.lean",folder/"windows")
        assert b"sorryAx" not in stdout
        for name in ("Correlated.sharedCheck","ReplayCorrelation.cut","ReplayCorrelation.accepted"):
            assert ("'"+name+"' depends on axioms").encode() in stdout
        bits=[k for k in stdout.splitlines() if k in (b"0",b"1")]
        assert bits==[b"1"]*counts["unique"]+[b"0"]*counts["negative"]
        return dict(commit=PIN,counts=dict(counts),input=streams,source=hashes,
                    lean=digest(src.encode()),driver=digest(Path(__file__).read_bytes()),
                    answer=digest(b"".join(bits)),seed=SEED)


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Assertions required")
    parser=argparse.ArgumentParser()
    parser.add_argument("--tree",type=Path,default=ROOT/"workspace/candidate")
    parser.add_argument("--short",action="store_true")
    parser.add_argument("--capture",type=Path)
    p=parser.parse_args()
    data=replay(p.tree,p.short)
    if p.short:
        print("pilot only")
    elif p.capture:
        with p.capture.open("x") as f:
            json.dump(data,f,sort_keys=True,indent=2)
            f.write("\n")
    else:
        assert data==json.loads((HERE/"results.json").read_text())
