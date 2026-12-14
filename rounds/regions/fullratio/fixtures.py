"""Test independent full integer expectations at representation boundaries."""
from pathlib import Path
import random
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"induction"))
import bench

K=2**64
R=2**128
P=2**251+17*2**192+1
C=2**96
M=R-1
DIVISORS=(1,2,17,10**16,K-2,K-1,K,K+1,10**21,C-1,C,C+1,M-1,M)
CASES=("ratio",)


def item(name="ratio"):
    return f"""pub fn {name}(x: u128, y: u128, d: u128) -> Option<u128> {{
    (x.wide_mul(y) / d.into()).try_into()
}}"""


def vectors():
    rng=random.Random(916005)
    for i,d in enumerate(DIVISORS):
        yield f"high_{i}",[(M,M,d)]
        yield f"edge_{i}",[(x,M,d) for x in range(max(d-1,0),min(d+3,R))]
        yield f"rate_{i}",[(x,y,d) for x,y in ((0,0),(M,0),(0,M),(M,d),(M,1),(1,M))]
        yield f"wide_{i}",[(rng.randrange(R),rng.randrange(R),d) for _ in range(5)]
        yield f"valid_{i}",[(rng.randrange(R),rng.randrange(d+1),d) for _ in range(6)]
    for i,p in enumerate((K*R,P,P*2,P*7,R*R-M*3)):
        for j,d in enumerate((K-1,K,C,M)):
            yield f"field_{i}_{j}",[(x,M,d) for x in range(p//M-1,min(p//M+3,R))]
    for i in range(16):
        yield f"random_{i}",[(rng.randrange(R),rng.randrange(R),rng.randrange(1,R))
                             for _ in range(8)]


def source():
    parts=[(HERE/"controls.cairo").read_text(),"#[inline(never)]",item()]
    for name,examples in vectors():
        parts.append(f"#[test]\nfn {name}() {{")
        assert examples
        for x,y,d in examples:
            assert 0<=x<R and 0<=y<R and 0<d<R
            q=x*y//d
            result=f"Some({q})" if q<R else "None"
            parts.append(f"    assert!(ratio({x}, {y}, {d}) == {result});")
        parts.append("}")
    for n,x in enumerate((0,1,M)):
        parts.append(f"""#[test]
#[should_panic(expected: ('Division by 0',))]
fn panic_{n}() {{ let _ = ratio({x}, {M}, 0); }}""")
    return "\n".join(parts)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
