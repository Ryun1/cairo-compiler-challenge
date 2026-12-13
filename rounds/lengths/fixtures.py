"""Measure identical versus distinct constants and consumers with different demands."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    code = []
    for n in (1,2,4,14,32,64):
        for kind in ("repeated","alternating","distinct"):
            values = [(0 if kind == "repeated" else i%2 if kind=="alternating" else i)
                      for i in range(n)]
            items = ", ".join(str(v) for v in values)
            code.extend(["#[inline(never)]",f"fn {kind}_{n}(x:u32) -> Array<u32> {{",
                         f"    array![x, {items}, x]", "}",
                         "#[test]",f"fn test_{kind}_{n}() {{",
                         f"    let result = {kind}_{n}(123);",
                         f"    assert!(result.len() == {n+2});",
                         "    assert!(*result.at(0) == 123);",
                         f"    assert!(*result.at({n+1}) == 123);"])
            # Test every emitted cell without introducing a second array literal.
            code += [f"    assert!(*result.at({i+1}) == {v});" for i,v in enumerate(values)]
            code.append("}")
    code.append("""
#[inline(never)]
fn dynamic(x:u32, flag:bool) -> Array<u32> {
    let mut out = array![x,7];
    if flag { out.append(7); }
    out.append(7);
    out
}
#[inline(never)]
fn unknown(x: u32) -> u32 { x + 7 }
#[inline(never)]
fn across_call(x:u32) -> Array<u32> {
    let mut out = array![x,7];
    out.append(unknown(x));
    out.append(7);
    out
}
#[test]
fn paths() {
    let a = dynamic(5,true);
    let b = dynamic(5,false);
    let c = across_call(5);
    assert!(a.len()==4 && *a.at(1)==7 && *a.at(3)==7);
    assert!(b.len()==3 && *b.at(1)==7 && *b.at(2)==7);
    assert!(c.len()==4 && *c.at(1)==7 && *c.at(2)==12 && *c.at(3)==7);
}
""")
    return "\n".join(code)+"\n"


bench.source = source
if __name__ == "__main__":
    bench.main()
