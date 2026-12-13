"""Exact widening, mixed amount widths, and borrowed-limb accounting."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"induction"))
import bench

R=2**128
M=R**2-1
WIDTHS={"u64":[64],"mixed":[64,32,16,8],"half":[128],"hybrid":[128,64,32,128]}
CASES={f"{key}_{n}":[widths[i%len(widths)] for i in range(n)]
       for key,widths in WIDTHS.items() for n in (2,3,4,5,7,9,15)}


def fixture(name):
    widths=CASES[name]
    params=", ".join(f"x{i}: u{w}" for i,w in enumerate(widths))
    expr=" - ".join(f"x{i}.into()" for i in range(len(widths)))
    return f"pub fn debit_{name}(balance:u256, {params})->u256 {{\n    balance - {expr}\n}}\n"


def word(x):
    assert 0<=x<=M
    return f"u256 {{low:{x%R},high:{x//R}}}"


def source():
    chunks=[(HERE/"controls.cairo").read_text()]
    for name,widths in CASES.items():
        chunks.append("#[inline(never)]\n"+fixture(name))
        top=[2**w-1 for w in widths]
        for label in ("small","large","drain"):
            chunks.append(f"#[test]\nfn {label}_{name}() {{")
            for i in range(4):
                xs=[(i+1)*(j+1) for j in range(len(top))] if label=="small" else [x-i for x in top]
                assert all(x<=t for x,t in zip(xs,top,strict=True))
                balance=dict(small=10000+i,large=64*R+i,drain=sum(xs))[label]
                result=balance-sum(xs)
                chunks.append(f"    assert!(debit_{name}({word(balance)},{','.join(map(str,xs))})=={word(result)});")
            chunks.append("}")
        for label,balance in (("first",0),("last",sum(top)-1)):
            chunks.append(f"""#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn {label}_{name}() {{ debit_{name}({word(balance)},{','.join(map(str,top))}); }}""")
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
