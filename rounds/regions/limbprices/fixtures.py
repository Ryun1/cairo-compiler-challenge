"""Check exact mathematical limbs and all overflow boundaries."""
from pathlib import Path
import random
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"induction"))
import bench

SEED=63111
R=2**128
T=2**123
CASES={**{f"rate_{w}":(w,None) for w in (8,16,32,64)},
       "scale":(128,10000),"edge":(128,T),"over":(128,T+1),"wrap":(128,2*T)}


def item(name,wide):
    width,value=CASES[name]
    arg="" if value is not None else f", n: u{width}"
    y=value if value is not None else "n.into()"
    expr=f"x.wide_mul({y})" if wide else f"x * {y}"
    return f"""pub fn {"full" if wide else "checked"}_{name}(x: u128{arg}) -> u{256 if wide else 128} {{
    {expr}
}}"""


def vectors(width,k):
    m=k or 2**width-1
    rng=random.Random(SEED+m)
    edge=(R+m-1)//m
    for i,x in enumerate((0,1,edge-1,edge,edge+1,R-1)):
        yield f"edge_{i}",[(x,m)]
    if k is None:
        for n in (0,1,2):
            yield f"rate_{n}",[(R-1,n)]
    ordinary=[]
    large=[]
    for _ in range(6):
        n=k or rng.randint(2,m)
        ordinary.append((rng.randrange((R+n-1)//n),n))
        large.append((rng.randint((R+n-1)//n,R-1),n))
    yield "ordinary",ordinary
    yield "large",large


def source():
    code=[(HERE/"controls.cairo").read_text()]
    for name,(width,k) in CASES.items():
        for wide in (False,True):
            label="full" if wide else "checked"
            code.append("#[inline(never)]\n"+item(name,wide))
            for profile,rows in vectors(width,k):
                overflow=not wide and rows[0][0]*rows[0][1]>=R
                code.append("#[test]")
                if overflow:
                    code.append("#[should_panic(expected: ('u128_mul Overflow',))]")
                code.append(f"fn {label}_{name}_{profile}() {{")
                for x,y in rows:
                    z=x*y
                    args=f"{x}" if k else f"{x}, {y}"
                    call=f"{label}_{name}({args})"
                    if overflow:
                        code.append(f"    {call};")
                        break
                    expected=f"u256 {{ low: {z%R}, high: {z//R} }}" if wide else str(z)
                    code.append(f"    assert!({call} == {expected});")
                code.append("}")
    return "\n".join(code)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
