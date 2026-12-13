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
PIN="e1f000cd8b1596549363ee538b703059bd1eb65e"
SOURCE="crates/cairo-lang-lowering/src/optimizations/proof/"
LEAN=("signed/Signed","drift/Drift","envelope/Envelope","crest/Crest",
      "schedulecheck/Checker","schedulecheck/Read")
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
    run("rustc","-O","-C","overflow-checks=yes","--edition=2024","query.rs",cwd=where)
    return {k:digest((where/k).read_bytes()) for k in ("query.rs","schedule.rs")}


def cases(short):
    # Exhaust the short alphabet used in the independent partition test.
    alphabet=list(product((0,1),((0,1),(1,1),(2,3))))
    for xs in product(alphabet,repeat=6 if not short else 4):
        yield 7,[(d,l,h) for d,(l,h) in xs]
    r=Random(SEED)
    for i in range(128 if short else 32768):
        n=r.choice((3,4,5,6,8,16,24,30,31,32,33,64))
        cap=r.choice((255,65535,2**31-1,2**64-1,2**127-1))
        amount=r.choice((1,7,15,cap//(2*n),cap//2,cap))
        base=r.randrange(2)
        xs=[]
        for j in range(n):
            direction=base^(j%2 if i%2 else r.randrange(2))
            size=r.choice((0,1,amount,min(cap,amount+1),max(0,amount-1)))
            if i%3==0 and j%2==0:
                low=high=amount
            else:
                high=size
                low=r.choice((0,high))
            xs.append((direction,low,high))
        yield cap,xs


def line(cap,steps):
    return " ".join([str(cap)]+[f"{d} {l} {h}" for d,l,h in steps])+"\n"


def collect(where,short):
    buf="".join(line(*e) for e in cases(short)).encode()
    choices=run(where/"query",input=buf)
    rows=choices.decode().splitlines()
    counts=Counter()
    distinct=set()
    for (cap,xs),row in zip(cases(short),rows,strict=True):
        counts["programs"]+=1
        cuts=list(map(int,row.split()))
        if not cuts:
            continue
        counts["scheduled"]+=1
        assert 3<=len(xs)<=32
        prev=len(xs)
        cost=len(xs)
        for i,j in zip(cuts[::2],cuts[1::2],strict=True):
            assert 0<=i<j-1 and j<=prev and xs[i][0]==xs[j-1][0]
            cost-=j-i-1
            prev=i
            counts["selected"]+=1
            first=xs[i][0]
            segment=[(int(d==first),l,h) for d,l,h in xs[i:j]]
            distinct.add(line(cap,segment))
        assert cost<1+sum(a[0]!=b[0] for a,b in zip(xs,xs[1:]))
    counts["unique"]=len(distinct)
    # Independently broken head, tail and interior bounds. For each
    # cap, the lower prefix (suffix) fault has a representable total.
    broken=set()
    for h in (7,255,65535,2**31-1,2**64-1,2**127-1):
        pos=(1,2,2)
        neg=(0,0,2)
        shortpos=(1,1,1)
        for xs in ([shortpos,neg,pos],[pos,neg,shortpos],[(1,h,h),neg,pos],
                   [(1,1,0),pos],[(1,-1,0),pos],[neg,pos],[pos,neg],
                   [pos],[pos]*33):
            broken.add(line(h,xs))
    for row in sorted(distinct):
        cap=int(row.split()[0])
        broken.add(row.replace(str(cap)+" ","-1 ",1))
        # A nonnegative zero-width prefix can have only zero increments.
        broken.add(row.split(" ",1)[0]+" 1 1 0 "+row.split(" ",4)[-1])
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
        for name in ("Schedule.reflect","Schedule.subtotal","Schedule.acceptSound"):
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
