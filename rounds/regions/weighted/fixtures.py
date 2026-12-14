"""Generate examples and exact independent natural arithmetic expectations."""
from pathlib import Path
import random
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"induction"))
import bench

WIDTHS=(8,16,32,64)
SCALE=(2,7_500_000_000,2**64-1)
K=2**64
R=K**2
SEED=603061
CASES={**{f"runtime_{w}":(w,None) for w in WIDTHS},
       **{f"scale_{i}":(64,k) for i,k in enumerate(SCALE)}}


def formula(x,y,d):
    q=x*y//d
    return f"Some({q})" if q<R else "None"


def item(name):
    width,value=CASES[name]
    rate="" if value is not None else f", y: u{width}"
    factor=value if value is not None else "y.into()"
    return f"""pub fn weighted_{name}(x: u128{rate}, d: u128) -> Option<u128> {{
    proportional(x, {factor}, d)
}}"""


def vectors(maximum,fixed):
    rng=random.Random(SEED+maximum)
    for i,d in enumerate((1,2,10**16,K-1,K,K+1,10**20,R-1)):
        yield f"limit_{i}",[(R-1,maximum,d)]
    crossing=(R*(maximum-1)+maximum-1)//maximum
    yield "cross",[(x,maximum,maximum-1) for x in range(crossing-2,min(R,crossing+2))]
    for key,lo,hi in (("small",1,K),("large",K,R)):
        yield key,[(rng.randrange(R),maximum if fixed else rng.randrange(maximum+1),
                    rng.randrange(lo,hi)) for _ in range(6)]
    yield "zero",[(0,maximum,1),(0,maximum,R-1)]
    if not fixed:
        yield "minimum_rate",[(R-1,0,1),(R-1,0,R-1),(R-1,1,1),(R-1,1,R-1)]


def source():
    code=[(HERE/"controls.cairo").read_text()]
    for name,(width,value) in CASES.items():
        code.append("#[inline(never)]\n"+item(name))
        fixed=value is not None
        for label,tests in vectors(value if fixed else 2**width-1,fixed):
            code.append(f"#[test]\nfn {name}_{label}() {{")
            for x,y,d in tests:
                args=f"{x}, {d}" if fixed else f"{x}, {y}, {d}"
                code.append(f"    assert!(weighted_{name}({args}) == {formula(x,y,d)});")
            code.append("}")
        args=f"{R-1}, 0" if fixed else f"{R-1}, {2**width-1}, 0"
        code.append(f"""#[test]
#[should_panic(expected: ('Division by 0',))]
fn {name}_panic() {{ let _ = weighted_{name}({args}); }}""")
    return "\n".join(code)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
