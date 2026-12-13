"""Conserved debit-first loops, different integer widths, failure and effect order."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"induction"))
import bench

R=2**128
M=R**2-1
WIDTHS=(8,16,32,64,128,256)


def fixture(width,form="assigned"):
    debit,credit=("balance -= amount;","spent += amount;") if form=="assigned" else (
        "balance = balance - amount;","spent = spent + amount;")
    value="*item" if width==256 else "(*item).into()"
    return f"""pub fn {form}_{width}(items: Span<u{width}>, initial: u256) -> (u256,u256) {{
    let mut balance=initial;
    let mut spent=0_u256;
    for item in items {{
        let amount:u256={value};
        {debit}
        {credit}
    }};
    (balance,spent)
}}
"""


def word(x):
    assert 0<=x<=M
    return f"u256{{low:{x%R},high:{x//R}}}"


def source():
    chunks=[(HERE/"controls.cairo").read_text()]
    for width in WIDTHS:
        maximum=2**width-1
        def values(xs):
            return "array!["+",".join(word(x) if width==256 else str(x) for x in xs)+"].span()"
        for form in ("assigned","explicit"):
            name=f"{form}_{width}"
            chunks.append("#[inline(never)]\n"+fixture(width,form))
            for n in (0,1,2,3,8,32,96):
                xs=[(37*i+19)%(maximum+1) for i in range(n)]
                if width==128:
                    xs=[maximum-i for i in range(n)]
                if width==256:
                    xs=[maximum//100-i for i in range(n)]
                opening=(R+1 if width<128 else M)
                expected=(word(opening-sum(xs)),word(sum(xs)))
                chunks.append(f"""#[test]
fn {name}_{n}() {{
    let got={name}({values(xs)},{word(opening)});
    assert!(got==({expected[0]},{expected[1]}));
}}""")
            chunks.append(f"""#[test]
fn exact_{name}() {{
    let got={name}({values([0,maximum,0])},{word(maximum)});
    assert!(got==({word(0)},{word(maximum)}));
}}""")
            for label,xs,opening in (("first",[maximum,1],0),("last",[0,maximum,1],maximum)):
                chunks.append(f"""#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn {label}_{name}() {{ {name}({values(xs)},{word(opening)}); }}""")
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
