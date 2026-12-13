"""Multiple statistics from the same source observations."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"induction"))
import bench


def programs():
    src=(HERE/"workloads.cairo").read_text()
    cases=[s.strip() for s in src.split("#[inline(never)]") if s.strip()]
    return {s.split('(')[0].split()[-1]:s+"\n" for s in cases}


def source():
    code=[(HERE/"workloads.cairo").read_text()]
    def test(name,args,expected):
        code.append(f"#[test]\nfn {name}_{n}() {{ assert!({name}({args}) == {expected}); }}")
    for n in (0,1,2,3,4,8,16,32,96,256):
        limit=2**32
        xs=[(i*808937+3)%limit for i in range(n)]
        ys=[(limit-1-i*295541127)%limit for i in range(n)]
        sx=[x-limit//2 for x in xs]
        sy=[y-limit//2 for y in ys]
        pair=lambda a,b:f"array!{list(zip(a,b,strict=True))}.span()"
        moments=lambda a,b:sum(x*y for x,y in zip(a,b,strict=True))
        us=pair(xs,ys)
        ss=pair(sx,sy)
        test("positions",us,(sum(xs),sum(ys)))
        test("movements",ss,(sum(sx),sum(sy)))
        test("moments",f"array!{sx}.span()",(sum(sx),moments(sx,sx)))
        test("covariance",ss,(sum(sx),sum(sy),moments(sx,sx),moments(sy,sy),moments(sx,sy)))
        test("revenue",us,(sum(xs),moments(xs,ys)))
        test("inventory",pair(xs,sy),(sum(xs),sum(sy),-moments(xs,sy)))
        test("risk",f"array!{sx}.span(),array!{sy}.span()",(sum(sx),sum(sy),moments(sx,sy)))
    return "\n".join(code)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
