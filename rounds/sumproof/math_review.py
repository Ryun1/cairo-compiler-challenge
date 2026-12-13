"""Compile the proofs and test worst-case headroom and cast witnesses."""
from collections import Counter
import hashlib
from itertools import combinations
import json
from pathlib import Path
import random
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
TEMP = HERE.parents[1]/"workspace/sumproofrun"
LIBRARY = ("Casts.lean","Sum.lean","Headroom.lean","Counterexamples.lean")
P = 2**251+17*2**192+1
W = 2**128
CAP = 2**64
A = (P-1)//W
PAIRS = tuple(combinations((8,16,32,64,128),2))


def require(condition,reason):
    if not condition:
        raise ValueError(reason)


def prove(code,goals):
    TEMP.mkdir(parents=True,exist_ok=True)
    text = "\n".join((HERE/p).read_text() for p in LIBRARY)+"\n"+code
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        proof = Path(tmp)/"Proof.lean"
        proof.write_text(text)
        proc = subprocess.run(["lean","-j2","-M2500","-DwarningAsError=true",proof],
                              capture_output=True,text=True,timeout=300)
        if proc.returncode!=0:
            raise RuntimeError(proc.stdout[-2600:]+proc.stderr[-1200:])
        require("sorryAx" not in proc.stdout,"unfinished proof")
        for name in ("admissible","length_iff","delay","gates_exact","gate_witness",
                     "promote","first_checked",*goals):
            require("'Checked.Reduction."+name+"'" in proc.stdout,"missing theorem "+name)
    return hashlib.sha256(text.encode()).hexdigest()


def cast(t,v):
    """Construct a witness for the expected branch of each conversion."""
    if v<t:
        require(v<W and (v+(W-t))%P<W,"raw and shifted RC")
        return True
    if t==W:
        x,y = divmod(v,W)
        fix = y+(W-1) if x==A else x+(W-A)
        require(0<x<W and y<W and fix%P<W and (x*W+y)%P==v,"incorrect u128 split")
    else:
        a,b = divmod(P-t,W-2)
        require(a==A and A<=b<W-2,"split parameters")
        x = min((v-t)//a,W-2)
        y = v-t-a*x
        require(0<=x<W-1 and 0<=y<W and (y+W-b)%P<W and
                (x*a+y+t)%P==v,"incorrect small-width split")
    return False


def eligible(elem,t,acc,n):
    if not cast(CAP,n):
        return False
    value = (acc+(n*(elem-1))%P)%P
    require(value == acc+n*(elem-1) < 2**192,"wrapped estimate")
    return cast(t,value)


def check_pair(i,j):
    elem,t = 2**i,2**j
    rng = random.Random(1000*i+j)
    stats = Counter()
    for acc in (0,1,t//2,t-elem,t-2,t-1):
        bound = (t-1-acc)//(elem-1)
        for n in (0,1,2,2**32-1,2**32,CAP-1,CAP,P-1,max(0,bound-1),bound,bound+1):
            ok = eligible(elem,t,acc,n)
            require(ok==(n<CAP and n<=bound),"boundary")
            stats["boundaries"] += 1
        for s in (0,1,P-2,P-1):
            for n in (0,1,2,31):
                e = (s+n)%P
                require((e+P-s)%P==n and all((s+k)%P!=e for k in range(n)),
                        "incorrect pop count")
                stats["spans"] += 1
        for _ in range(64):
            xs = [rng.randrange(elem) for _ in range(rng.randrange(33))]
            old = acc
            for y in xs:
                if old+y>=t:
                    old = None
                    break
                old += y
            exact = (acc+sum(xs))%P
            require((exact if cast(t,exact) else None)==old,"late check disagreement")
            if eligible(elem,t,acc,len(xs)):
                require(old==exact and old<t,"unsafe fast prefix")
                stats["fast"] += 1
            else:
                stats["fallback"] += 1
        for v in (0,1,t-1,t,W-1,W,P-2,P-1):
            require(cast(t,v)==(v<t),"cast failed")
            stats["conversions"] += 1
    return stats


if __name__=="__main__":
    totals = Counter()
    for i,j in PAIRS:
        totals.update(check_pair(i,j))
    print(json.dumps(dict(pairs=len(PAIRS),tests=totals,proof_sha256=prove("",[])),indent=2))
