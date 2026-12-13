"""Measure conditional loop tails with different acceptance rates and element sizes."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"induction"))
import bench

P=2**251+17*2**192+1


def programs():
    src=(HERE/"workloads.cairo").read_text()
    cases=[s.strip() for s in src.split("#[inline(never)]") if s.strip()]
    return {s.split('(')[0].split()[-1]:s+"\n" for s in cases}


def source(lengths=(0,1,2,3,4,8,16,32,96,256)):
    code=[(HERE/"workloads.cairo").read_text()]
    def test(name,xs,threshold,expected):
        label=f"{name}_{mode}_{n}"
        value=f"array!{expected}" if isinstance(expected,list) else expected
        case=f"{name}(array!{xs}.span(), {threshold})"
        if n==256:
            ty={"select_indices":"u32","select_prices":"u64","select_rows":"(u16,u128)",
                "running_check":"u32","match_positions":"u32"}[name]
            args=f"{label}_data()"
            code.append(f"#[inline(never)]\nfn {label}_data() -> Array<{ty}> {{ array!{xs} }}")
            case=f"{name}({args}.span(), {threshold})"
        code.append(f"#[test]\nfn {label}() {{ assert!({case} == {value}); }}")
    for n in lengths:
        xs=[(i*37+13)%409 for i in range(n)]
        prices=[(x<<42)+i for i,x in enumerate(xs)]
        rows=[(x,(p<<63)+1) for x,p in zip(xs,prices,strict=True)]
        for mode,limit in (("none",0),("few",99),("half",204),("all",410)):
            ix=[i for i,x in enumerate(xs) if x<limit]
            test("select_indices",xs,limit,ix)
            test("select_prices",prices,limit<<42,[prices[i] for i in ix])
            test("select_rows",rows,limit,[price for count,price in rows if count>=limit])
            state=0
            for i in ix:
                state=(state*7+i)%P
            test("running_check",xs,limit,state)
            tags=[int(x<limit) for x in xs]
            test("match_positions",tags,1,ix)
    return "\n".join(code)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
