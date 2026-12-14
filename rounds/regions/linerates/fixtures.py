"""Compare inline and helper sources against the same exact arithmetic vectors."""
from importlib.util import module_from_spec,spec_from_file_location
from pathlib import Path
import random

HERE=Path(__file__).resolve().parent
spec=spec_from_file_location("prior_prices",HERE.parent/"weighted/fixtures.py")
previous=module_from_spec(spec)
spec.loader.exec_module(previous)
bench=previous.bench
CASES=previous.CASES
R=previous.R


def item(name):
    width,value=CASES[name]
    expr=value if value else "y.into()"
    call=f"proportional(x, {expr}, d)"
    source=previous.item(name)
    assert source.count(call)==1
    return source.replace(call,f"(x.wide_mul({expr}) / d.into()).try_into()")


def fixed():
    rng=random.Random(308212)
    for width in previous.WIDTHS:
        for d in (2,10000,10**16):
            n=f"static_{width}_{d}"
            yield f"""#[inline(never)]
fn {n}(x: u128, rate: u{width}) -> Option<u128> {{
    (x.wide_mul(rate.into()) / {d}).try_into()
}}"""
            cap=2**width-1
            cross=(R*d+cap-1)//cap
            ordinary=[(rng.randrange(R),rng.randrange(cap+1)) for _ in range(6)]
            high=[(R-1,y) for y in (0,1,min(d,cap),cap)]
            edge=[(min(R-1,cross+j),cap) for j in (-2,-1,0,1)]
            for label,points in (("ordinary",ordinary),("max",high),("cross",edge)):
                yield f"#[test]\nfn {n}_{label}() {{"
                for x,y in points:
                    expected=previous.formula(x,y,d)
                    yield f"    assert!({n}({x}, {y}) == {expected});"
                yield "}"


def source():
    src=previous.source()
    old=(previous.HERE/"controls.cairo").read_text()
    assert src.startswith(old)
    src=(HERE/"controls.cairo").read_text()+src[len(old):]
    for name in CASES:
        assert src.count(previous.item(name))==1
        src=src.replace(previous.item(name),item(name))
    return src+"\n".join(fixed())+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
