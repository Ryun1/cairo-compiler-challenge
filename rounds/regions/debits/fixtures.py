"""Check exact u256 balances, every borrow and first vs last failure."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/"induction"))
import bench

R=2**128
M=R**2-1
CASES=(2,3,4,5,7,9,15)


def fixture(n):
    params=", ".join(f"x{i}: u256" for i in range(n+1))
    body=" - ".join(f"x{i}" for i in range(n+1))
    return f"pub fn debit_{n}({params})->u256 {{\n    {body}\n}}\n"


def evaluate(xs):
    assert all(0<=x<=M for x in xs)
    value=xs[0]
    for i,x in enumerate(xs[1:]):
        if x>value:
            return None,i
        value-=x
    return value,None


def word(v):
    assert 0<=v<=M
    return f"u256 {{ low: {v%R}, high: {v//R} }}"


def source():
    chunks=[(HERE/"controls.cairo").read_text()]
    for n in CASES:
        name=f"debit_{n}"
        chunks.append("#[inline(never)]\n"+fixture(n))
        for kind in ("no_borrow","full_borrow","boundary","every_borrow"):
            chunks.append(f"#[test]\nfn {kind}_{name}() {{")
            for i in range(n+1 if kind=="every_borrow" else 8):
                high=[(1+i+j)*R for j in range(n)]
                if kind=="no_borrow":
                    xs=[M-i]+[x+i+j for j,x in enumerate(high)]
                elif kind=="full_borrow":
                    xs=[(R-1)*R+i]+[x+R-i-j-1 for j,x in enumerate(high)]
                elif kind=="every_borrow":
                    xs=[(R-1)*R]+[x+R-1 if j<i else x for j,x in enumerate(high)]
                else:
                    debt=[x+R-1-i for x in high]
                    xs=[sum(debt)]+debt
                expected,at=evaluate(xs)
                assert expected is not None and at is None and expected==xs[0]-sum(xs[1:])
                borrow=(sum(x%R for x in xs[1:])-xs[0]%R+R-1)//R
                if kind=="boundary":
                    assert expected==0
                else:
                    assert borrow==dict(every_borrow=i,full_borrow=n,no_borrow=0)[kind]
                chunks.append(f"    assert!({name}({','.join(map(word,xs))})=={word(expected)});")
            chunks.append("}")
        for label,xs in (("early",[0,1]+[0]*(n-1)),
                         ("late",[M]+[1]*(n-1)+[M-n+2]),
                         ("minimum",[0]+[M]*n),
                         ("middle",[M//2]+[1]*(n//2)+[M]+[0]*(n-n//2-1))):
            result,at=evaluate(xs)
            assert result is None and at==dict(early=0,late=n-1,minimum=0,middle=n//2)[label]
            chunks.append(f"""#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn {label}_{name}() {{ {name}({','.join(map(word,xs))}); }}""")
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
