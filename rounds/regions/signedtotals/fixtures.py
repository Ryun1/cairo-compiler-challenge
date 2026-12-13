"""Signed, mixed-width and product reductions plus failure-order controls."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"induction"))
import bench

# Input bits, second operand bits, accumulator bits, operation.
CASES={
    "small":(8,0,64,"add"),
    "change":(32,0,64,"add"),
    "reverse":(16,0,64,"reverse"),
    "restock":(16,0,64,"sub"),
    "delta":(64,0,128,"add"),
    "discount":(64,0,128,"sub"),
    "adjustment":(16,16,64,"add"),
    "charge":(32,32,128,"add"),
    "balance":(64,32,128,"add"),
    "deduct":(64,32,128,"sub"),
    "past_max":(32,0,64,"sub"),
    "large_product":(64,64,128,"add"),
    "large_debit":(64,64,128,"sub"),
}


def fixture(name):
    x,y,width,op=CASES[name]
    args=f"xs: Span<i{x}>"
    term=f"let amount: i{width} = (*xs.at(i)).into();"
    amount="amount"
    if y:
        args+=f", ys: Span<i{y}>"
        term+=f"\n        let count: i{width} = (*ys.at(i)).into();"
        amount+=" * count"
    update={"add":"total += "+amount,"sub":"total -= "+amount,
            "reverse":"total = "+amount+" + total"}[op]
    return f"""pub fn indexed_{name}({args}) -> i{width} {{
    let mut i = 0;
    let mut total = 0_i{width};
    while i < xs.len() {{
        {term}
        {update};
        i += 1;
    }};
    total
}}
"""


def source():
    code=[(HERE/"controls.cairo").read_text()]
    for name,(x,y,width,op) in CASES.items():
        code.append("#[inline(never)]\n"+fixture(name))
        lo=-(1<<(x-1))
        hi=-lo-1
        minimum=-(1<<(width-1))
        maximum=-minimum-1
        for n in (0,1,2,3,8,32,96,256):
            xs=[(i*23797+37)%(1<<x)+lo if i%3==0 else
                (hi if i%3==1 else lo) for i in range(n)]
            args=f"array!{xs}.span()"
            ys=[1]*n
            if y:
                bottom=-(1<<(y-1))
                ys=[(bottom,-bottom-1,0,-1,1)[i%5] for i in range(n)]
                args+=f", array!{ys}.span()"
            result=0
            failure=None
            for a,b in zip(xs,ys,strict=True):
                result+=a*b*(-1 if op=="sub" else 1)
                if not minimum<=result<=maximum:
                    failure=f"i{width}_{op} "+("Underflow" if result<minimum else "Overflow")
                    break
            call=f"indexed_{name}({args})"
            code.append("#[test]")
            if failure:
                code.append(f"#[should_panic(expected: ('{failure}',))]")
                body=f"{call};"
            else:
                body=f"assert!({call} == {result});"
            code.append(f"fn {name}_{n}() {{ {body} }}")
    return "\n".join(code)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
