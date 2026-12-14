"""Vary both operand widths while preserving the same runtime denominator."""
from fixtures import HERE,K,R,bench

WIDTHS=(8,16,32,64)


def source():
    code=["""use core::num::traits::WideMul;

fn proportional(x: u128, y: u128, d: u128) -> Option<u128> {
    (x.wide_mul(y) / d.into()).try_into()
}
"""]
    for a in WIDTHS:
        for b in WIDTHS:
            name=f"narrow_{a}_{b}"
            code.append(f"""#[inline(never)]
fn {name}(x: u{a}, y: u{b}, d: u128) -> Option<u128> {{
    proportional(x.into(), y.into(), d)
}}
""")
            x,y=2**a-1,2**b-1
            for label,d in (("one",1),("tiny",5),("large",K),("maximum",R-1)):
                code.append(f"""#[test]
fn {name}_{label}() {{
    assert!({name}({x}, {y}, {d}) == Some({x*y//d}));
}}
""")
            code.append(f"""#[test]
#[should_panic(expected: ('Division by 0',))]
fn {name}_zero() {{ let _ = {name}(0, {y}, 0); }}
""")
    return "\n".join(code)


if __name__=="__main__":
    bench.source=source
    bench.main()
