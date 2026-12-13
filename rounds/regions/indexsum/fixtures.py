"""Boundary and representative applications of checked-index accumulators."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"induction"))
import bench

CASES={
    "tiny":(8,64),
    "small":(16,64),
    "basic":(32,64),
    "big":(32,128),
    "wide":(64,128),
    "weighted":(32,128),
    "dot":(32,128),
    "invoice":(32,128),
    "receipt":(64,128),
    "past_bound":(64,128),
}
RATE=2**16-1


def fixture(name):
    width,bits=CASES[name]
    args=f"items: Span<u{width}>"
    body=f"let amount: u{bits} = (*items.at(i)).into();"
    charge="amount"
    if name in ("weighted","invoice"):
        args+=", rate:u16"
        body+="\n        let mul:u128 = rate.into();"
        charge="amount * mul" if name=="weighted" else "amount * mul + amount"
    if name in ("dot","receipt","past_bound"):
        qty={"dot":32,"receipt":32,"past_bound":64}[name]
        args+=f", counts:Span<u{qty}>"
        body+="\n        let mul:u128 = (*counts.at(i)).into();"
        charge="amount * mul"
    return f"""pub fn indexed_{name}({args}) -> u{bits} {{
    let mut i = 0;
    let mut total = 0_u{bits};
    while i < items.len() {{
        {body}
        total += {charge};
        i += 1;
    }};
    total
}}
"""


def source():
    code=[(HERE/"controls.cairo").read_text()]
    for name,(width,bits) in CASES.items():
        maximum=2**width-1
        code.append("#[inline(never)]\n"+fixture(name))
        for n in (0,1,2,3,4,8,16,32,96):
            xs=[maximum-i for i in range(n)]
            aux=""
            total=sum(xs)
            if name in ("weighted","invoice"):
                aux=f", {RATE}"
                total*=RATE+(name=="invoice")
            if name in ("dot","receipt","past_bound"):
                ys=[(2**32-1)-(3*i) for i in range(n)]
                aux=f", array!{ys}.span()"
                total=sum(x*y for x,y in zip(xs,ys))
            assert 0<=total<2**bits
            code.append(f"""#[test]
fn {name}_{n}(){{
    assert!(indexed_{name}(array!{xs}.span(){aux})=={total});
}}""")
    return "\n".join(code)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
