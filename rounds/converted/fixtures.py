"""Explicit and implicit widened operands, including both ends of the allowed length."""
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench

WIDTHS=(8,16,32,64,128)

def source():
    lines=[]
    for w in WIDTHS:
        for kind in ("inline","packed"):
            for n in (2,3,4,5,8,16,32):
                name=f"{kind}_{w}_{n}"
                ws=[w]+[w if kind=="inline" else WIDTHS[i%5] for i in range(n)]
                args=", ".join(f"x{i}: u{width}" for i,width in enumerate(ws))
                lines.extend(["#[inline(never)]",f"fn {name}({args})->u256 {{"])
                pre=1 if kind=="inline" else len(ws)
                for i in range(pre):
                    lines.append(f"    let v{i}:u256 = x{i}.into();")
                expr=" - ".join(f"v{i}" if i<pre else f"x{i}.into()" for i in range(n+1))
                lines.extend(["    "+expr,"}"])
                top=[2**b-1 for b in ws]
                def case(label,xs):
                    value=xs[0]
                    assert len(xs)==len(top) and all(0<=x<=t for x,t in zip(xs,top))
                    for x in xs[1:]:
                        if x>value:
                            value=None
                            break
                        value-=x
                    lines.append("#[test]")
                    call=f"{name}({','.join(map(str,xs))})"
                    if value is None:
                        lines.append("#[should_panic(expected: ('u256_sub Overflow',))]")
                        body=f"{call};"
                    else:
                        body=f"assert!({call}=={value});"
                    lines.append(f"fn {label}_{name}() {{ {body} }}")
                case("exact",[n]+[1]*n)
                case("large",[top[0]]+[1]*n)
                case("zero",[0]*(n+1))
                case("early",[0]+top[1:])
                case("late",[n-1]+[1]*n)
                case("limit",top)
    return "\n".join(lines)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
