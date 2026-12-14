"""Independent nonnegative polynomial workloads and no-wrap boundaries."""
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/"induction"))
import bench

R = 2**128
N = R**2
SEED = 257321
CASES = {f"invoice_{n}": [128,64]*n for n in (1,2,4,8,16)}
CASES.update({
    "mixed": [128,8,128,16,128,32,128,64],
    "basket": [64,64,128,64,32,128],
    "subtotal": [64,64],
    "quadratic": [64,64,64,64],
    "cubic": [128,32,64],
    "fixed": [128,128],
    "direct": [128,32],
    "narrow": [64,64],
    "opaque": [128,128],
    "endpoint": [128,64,32,16,8],
    "over_field": [128,64,32,16,8,8],
})


def formula(name, xs):
    if name=="subtotal":
        return (xs[0]+xs[1])**2
    if name=="quadratic":
        return (xs[0]+xs[1])*(xs[2]+xs[3])
    if name=="cubic":
        return xs[0]*xs[1]*xs[2]
    if name=="fixed":
        return xs[0]*10000 + xs[1]*15
    if name in ("endpoint","over_field"):
        result=1
        for x in xs:
            result*=x
        return result
    return sum(a*b for a,b in zip(xs[::2],xs[1::2],strict=True))


def fixture(name):
    widths=CASES[name]
    params=", ".join(f"x{i}: u{w}" for i,w in enumerate(widths))
    lets=[f"    let a{i}: u256 = x{i}.into();" for i in range(len(widths))]
    body=" + ".join(f"a{i} * a{i+1}" for i in range(0,len(widths),2))
    if name=="subtotal":
        lets.append("    let subtotal = a0 + a1;")
        body="subtotal * subtotal"
    elif name=="quadratic":
        body="(a0 + a1) * (a2 + a3)"
    elif name in ("cubic","endpoint","over_field"):
        body=" * ".join(f"a{i}" for i in range(len(widths)))
    elif name=="fixed":
        body="a0 * 10000 + 15 * a1"
    elif name=="direct":
        lets=[]
        body="x0.into() * x1.into()"
    return "\n".join([f"pub fn price_{name}({params}) -> u256 {{",*lets,"    "+body,"}",""])


def word(x):
    assert 0<=x<N
    return f"u256 {{ low: {x%R}, high: {x//R} }}"


def vectors(widths):
    rng=random.Random(SEED+len(widths))
    top=[2**w-1 for w in widths]
    yield "zero", [[0]*len(top)]
    yield "retail", [[(i+1)*(j+2) for i in range(len(top))] for j in range(4)]
    yield "max", [top]
    yield "mixed", [[rng.randrange(m+1) for m in top] for _ in range(4)]


def source():
    chunks=[(HERE/"controls.cairo").read_text()]
    for name,widths in CASES.items():
        chunks.append("#[inline(never)]\n"+fixture(name))
        for label,vectors_for_test in vectors(widths):
            chunks.append(f"#[test]\nfn {label}_{name}() {{")
            for xs in vectors_for_test:
                expected=word(formula(name,xs))
                args=", ".join(map(str,xs))
                chunks.append(f"    assert!(price_{name}({args}) == {expected});")
            chunks.append("}")
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
