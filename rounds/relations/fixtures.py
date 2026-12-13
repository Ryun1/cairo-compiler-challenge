"""Independent arithmetic witnesses, negative paths and coefficient stress."""
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    rng = random.Random(677)
    code = []
    for width in (8,16,32,64,128):
        t=f"u{width}"
        limit=2**width-1
        code.append(f"""
#[inline(never)]
fn roundtrip_{t}(x:{t}, y:{t}, z:{t}) -> {t} {{
    let left = x - (y+z);
    left + z + y
}}
#[inline(never)]
fn regroup_{t}(x:{t}, y:{t}, z:{t}) -> ({t},{t}) {{
    let a = x + y + z;
    let b = z + x + y;
    (a,b)
}}
#[inline(never)]
fn cancel_{t}(x:{t}, y:{t}, z:{t}) -> {t} {{
    let a = x + y;
    let b = a + z;
    b - (z + y)
}}
#[inline(never)]
fn branch_{t}(x:{t}, y:{t}, flag:bool) -> ({t},{t}) {{
    let a = if flag {{ x + y }} else {{ 0 }};
    (a,y + x)
}}
""")
        rows=[(0,0,0),(limit,0,0),(0,0,limit),(1,limit-2,1)]
        for _ in range(12):
            x = rng.randrange(limit+1)
            y = rng.randrange(limit-x+1)
            z = rng.randrange(limit-x-y+1)
            rows.append((x,y,z))
        for kind in ("roundtrip","regroup","cancel","branch"):
            code += ["#[test]",f"fn test_{kind}_{t}() {{"]
            for i,(x,y,z) in enumerate(rows):
                total=x+y+z
                args,expected={"roundtrip":(f"{total},{y},{z}",total),
                               "regroup":(f"{x},{y},{z}",(total,total)),
                               "cancel":(f"{x},{y},{z}",x),
                               "branch":(f"{x},{y},{str(bool(i%2)).lower()}",(x+y if i%2 else 0,x+y))}[kind]
                code.append(f"    assert!({kind}_{t}({args}) == {expected});")
            code.append("}")
        for kind,call,op in (("early",f"cancel_{t}({limit},1,0)","add"),
                             ("late",f"cancel_{t}({limit-1},1,1)","add"),
                             ("overdraw",f"roundtrip_{t}(2,1,2)","sub"),
                             ("nondominating",f"branch_{t}({limit},1,false)","add")):
            code.append(f"""
#[test]
#[should_panic(expected: ('{t}_{op} Overflow',))]
fn {kind}_{t}() {{ {call}; }}
""")
    code.append("""
#[inline(never)]
fn balances(x:u64,y:u64,z:u64) -> Array<u64> {
    let mut events = array![x];
    let a = x-y;
    events.append(a);
    let b = a-z;
    events.append(b);
    events.append(b+(z+y));
    events
}
#[test]
fn order() { assert!(balances(51,11,3)==array![51,40,37,51]); }
#[inline(never)]
fn change(a:u32,b:u32,c:u32) -> u32 { a - b + c }
#[test]
fn unrelated() { assert!(change(59,29,3)==33); }
#[inline(never)]
fn join(a:u32,b:u32,c:u32,flag:bool) -> u32 {
    let sub = if flag { a-b } else { a-c };
    sub + b
}
#[test]
fn differing_inputs() {
    assert!(join(16,3,9,true)==16);
    assert!(join(16,3,9,false)==10);
}
#[inline(never)]
fn double(x:u128) -> u128 {
    let y = x;
""")
    code.extend("    let y = y + y;" for _ in range(69))
    code.append("""
    (y + x) - y
}
#[test]
fn coefficient_limit() { assert!(double(3)==3); }
#[test]
#[should_panic(expected: ('u128_add Overflow',))]
fn coefficient_panic() { double(0x1000000000000000); }
""")
    return "\n".join(code)+"\n"


bench.source = source
if __name__ == "__main__":
    bench.main()
