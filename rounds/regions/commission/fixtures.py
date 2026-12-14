"""Typed quotient checks with unmodified denominator and panic semantics."""
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/"induction"))
import bench

R = 2**128
WIDTHS=(8,16,32,64)
DENOMS=(2,100,10_000,2**58-1,2**58)
SEED=71280


def expected(x,y,d,up):
    q=(x*y+(d-1 if up else 0))//d
    return f"Some({q})" if q<R else "None"


def source():
    chunks=[(HERE/"controls.cairo").read_text()]
    rng=random.Random(SEED)
    for width in WIDTHS:
        cap=2**width-1
        for j,d in enumerate(DENOMS):
            for up in (False,True):
                kind="ceil" if up else "floor"
                name=f"{kind}_{width}_{j}"
                numerator=f"{kind}_ratio(x, y.into(), {d})"
                chunks.append(f"""
#[inline(never)]
fn ratio_{name}(x: u128, y: u{width}) -> Option<u128> {{
    {numerator}
}}
""")
                rates=[0,1,min(cap,d-1),min(cap,d),min(cap,d+1),cap]
                crossing=(R*d+cap-1)//cap
                sample=[(rng.randrange(R),rng.randrange(cap+1)) for _ in range(5)]
                for label,points in (
                    ("retail",[(100_019,min(50,cap)),(0,cap)]),
                    ("limit",[(R-1,k) for k in rates]),
                    ("cross",[(min(R-1,crossing+v),cap) for v in (-2,-1,0,1)]),
                    ("sample",sample),
                ):
                    chunks.append(f"#[test]\nfn {label}_{name}() {{")
                    for x,y in points:
                        chunks.append(f"    assert!(ratio_{name}({x}, {y}) == {expected(x,y,d,up)});")
                    chunks.append("}")
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
