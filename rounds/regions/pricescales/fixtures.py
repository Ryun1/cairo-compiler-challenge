"""Check exact floor and ceiling outputs around each static planner boundary."""
from pathlib import Path
import random
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"induction"))
import bench

P=2**251+17*2**192+1
R=2**128
M=R-1
K=2**64
# Largest denominator whose inclusive bound still admits the short algorithm.
EDGE=(P-1)//R-1
DIVISORS=(2,10**6,2**58-1,2**58,EDGE//K,EDGE//K+1,
          10**18,K-1,K,K+1,10**27,2**96,2**122,EDGE,EDGE+1,M)
VARIANTS={"full":128,"pure":128,"narrow":64,"up":64}


def expression(kind,d):
    return {"full":f"(x.wide_mul(y) / {d}).try_into()",
            "pure":f"floor_ratio(x, y, {d})",
            "narrow":f"(x.wide_mul(y.into()) / {d}).try_into()",
            "up":f"ceil_ratio(x, y.into(), {d})"}[kind]


def vectors(d,width,ceil):
    rng=random.Random(3769+d+width+int(ceil))
    top=2**width-1
    adjustment=d-1 if ceil else 0
    threshold=(R*d-adjustment+top-1)//top
    for label,points in (
        ("cap",[(M,top),(M,min(d,top)),(0,top),(M,0)]),
        ("edge",[(min(M,threshold+j),top) for j in (-2,-1,0,1)]),
        ("ordinary",[(rng.randrange(R),rng.randrange(top+1)) for _ in range(4)])):
        expected=[]
        for x,y in points:
            q=(x*y+adjustment)//d
            expected.append((x,y,f"Some({q})" if q<R else "None"))
        yield label,expected


def source():
    lines=[(HERE/"controls.cairo").read_text()]
    for i,d in enumerate(DIVISORS):
        for kind,width in VARIANTS.items():
            name=f"scale_{kind}_{i}"
            lines.append(f"""#[inline(never)]
fn {name}(x: u128, y: u{width}) -> Option<u128> {{
    {expression(kind,d)}
}}""")
            for label,points in vectors(d,width,kind=="up"):
                lines.append(f"#[test]\nfn {name}_{label}() {{")
                for x,y,output in points:
                    lines.append(f"    assert!({name}({x}, {y}) == {output});")
                lines.append("}")
    return "\n".join(lines)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
