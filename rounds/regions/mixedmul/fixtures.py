"""Unmodified OpenZeppelin arithmetic and independent four-limb controls."""
import hashlib
from pathlib import Path
import random
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"induction"))
import bench
from measure import WORK

OZ=WORK/"flow-staking/openzeppelin/packages/utils/src/math.cairo"
SHA="c707381bbdbe984a5b613f7487cf4ca12d56a523c8b2425ac33a1148d5e08552"
K,R=2**64,2**128
N=R*R
M=N-1


def math():
    code=OZ.read_bytes()
    if hashlib.sha256(code).hexdigest()!=SHA:
        raise ValueError("Wrong OpenZeppelin math library")
    return code.decode()


def products():
    edge=(0,1,2,K-1,K,K+1,R-1,R,R+1,K*R-1,K*R,K*R+1,N//2-1,N//2,M-1,M)
    for i,n in enumerate(edge):
        yield f"edge_{i}",[(n,j) for j in edge]
    rng=random.Random(191120)
    for bits in (64,128,192,255,256):
        for i in range(6):
            yield f"random_{bits}_{i}",[(rng.getrandbits(bits),rng.getrandbits(bits))
                                       for _ in range(8)]


def quotes():
    for group,(x,y,d) in {
        "zero":(0,0,1),
        "one":(1,1,1),
        "assets":(101*10**18,100001,100000),
        "fraction":(10**18+7,1234567,10**6),
        "price":(10**27+3,10**27+1,10**27),
        "whole":(R-1,R-1,R),
        "diagonal":(R+5,K*R-17,R+8),
        "large":(M-17,2**243,2**246),
        "limit":(M,M,M),
        "carry":(M-1,M-1,M-2),
        "overflow":(M,M,M-1),
        "oversize":(M,M,1),
        "divzero":(M,M,0),
    }.items():
        for mode in ("Floor","Ceil","Trunc","Expand"):
            if d==0:
                expected="mul_div division by zero"
            else:
                q,r=divmod(x*y,d)
                rounded=q+int(r>0 and mode in ("Ceil","Expand"))
                expected=("mul_div quotient > u256" if q>M else
                          "u256_add Overflow" if rounded>M else rounded)
            yield f"{group}_{mode.lower()}",x,y,d,mode,expected


def source():
    lines=["mod math {\n"+math()+"}\n",(HERE/"controls.cairo").read_text()]
    for name,items in products():
        lines.append(f"#[test]\nfn {name}() {{")
        for x,y in items:
            words=[x*y//R**i%R for i in range(4)]
            lines.append(f"    check({x}, {y}, {', '.join(map(str,words))});")
        lines.append("}")
    for name,x,y,d,mode,expected in quotes():
        call=f"math::u256_mul_div({x}, {y}, {d}, math::Rounding::{mode})"
        lines.append("#[test]")
        if isinstance(expected,str):
            lines.append(f"#[should_panic(expected: ('{expected}',))]")
            lines.append(f"fn oz_{name}() {{ let _ = {call}; }}")
        else:
            lines.append(f"fn oz_{name}() {{ assert!({call} == {expected}); }}")
    return "\n".join(lines)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
