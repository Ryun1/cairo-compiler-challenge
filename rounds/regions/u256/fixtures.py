"""Exact u256 regions. Keep success and failure paths separate."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/"induction"))
import bench

R=2**128
M=R**2-1
GRAPHS={}
for k in (2,3,4,5,7,9,15):
    GRAPHS[f"linear_{k}"]=(k+1,[(0,1)]+[(k+i,i+1) for i in range(1,k)])
GRAPHS["balanced"]=(8,[(0,1),(2,3),(4,5),(6,7),(8,9),(10,11),(12,13)])
GRAPHS["shared"]=(4,[(0,1),(4,2),(4,3),(5,6)])
GRAPHS["doubling"]=(2,[(0,1),(2,2),(3,3),(4,4)])


def fixture(name):
    count,edges=GRAPHS[name]
    params=", ".join(f"x{i}: u256" for i in range(count))
    body=[f"pub fn {name}({params})->u256 {{"]
    for i,(a,b) in enumerate(edges,count):
        body.append(f"    let x{i} = x{a} + x{b};")
    return "\n".join(body+[f"    x{count+len(edges)-1}","}"])+"\n"


def evaluate(name,xs):
    count,edges=GRAPHS[name]
    assert len(xs)==count and all(0<=x<=M for x in xs)
    values=list(xs)
    for i,(a,b) in enumerate(edges):
        n=values[a]+values[b]
        if n>M:
            return None,i
        values.append(n)
    return values[-1],None


def word(v):
    assert 0<=v<=M
    return f"u256 {{ low: {v%R}, high: {v//R} }}"


def source():
    chunks=[(HERE/"controls.cairo").read_text()]
    for name,(n,edges) in GRAPHS.items():
        chunks.append("#[inline(never)]\n"+fixture(name))
        weight,_=evaluate(name,[1]+[0]*(n-1))
        leaves,_=evaluate(name,[1]*n)
        for kind in ("no_carry","full_carry","boundary"):
            chunks.append(f"#[test]\nfn {kind}_{name}() {{")
            for i in range(8):
                xs=[(1+i+j)*R for j in range(n)]
                if kind=="no_carry":
                    xs=[x+i+j for j,x in enumerate(xs)]
                elif kind=="full_carry":
                    xs=[x+R-i-j-1 for j,x in enumerate(xs)]
                else:
                    xs=[0]+[(j+1)*R-1-i for j in range(1,n)]
                    extra,_=evaluate(name,xs)
                    xs[0]=(M-extra)//weight
                expected,at=evaluate(name,xs)
                assert expected is not None and at is None
                carry,_=evaluate(name,[x%R for x in xs])
                if kind!="boundary":
                    assert carry//R==(0 if kind=="no_carry" else leaves-1)
                chunks.append(f"    assert!({name}({','.join(map(word,xs))})=={word(expected)});")
            chunks.append("}")
        late=[M]+[0]*(n-2)+[1] if weight==1 else [M//weight+1]+[0]*(n-1)
        for label,xs in (("early",[M,1]+[0]*(n-2)),("late",late)):
            result,at=evaluate(name,xs)
            assert result is None and at==(0 if label=="early" else len(edges)-1)
            chunks.append(f"""#[test]
#[should_panic(expected: ('u256_add Overflow',))]
fn {label}_{name}() {{ {name}({','.join(map(word,xs))}); }}""")
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
