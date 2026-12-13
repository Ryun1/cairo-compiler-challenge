"""Generate branching decompositions with independent Python expectations."""
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    rng = random.Random(77)
    xs = [0,1,2,3,4,15,16,17,255,256,257,65535,65536,65537,
          2**32-1,2**32,2**64-1,2**64,2**96-1,2**128-1]
    xs += [rng.randrange(1<<128) for _ in range(32-len(xs))]
    chunks = []
    for label,d,e in (("bytes",65536,256),("decimal",10000,100),("uneven",667,23),
                      ("huge",2**64,2**32),("edge",2**80,2**42),("cuts",2**80,2**43)):
        chunks.append(f"""
#[inline(never)]
fn {label}(x:u128) -> (u128,u128,u128,u128) {{
    let hi = x / {d};
    let lo = x % {d};
    (hi / {e},hi % {e},lo / {e},lo % {e})
}}
#[test]
fn test_{label}() {{""")
        for x in xs:
            expected = divmod(x//d,e) + divmod(x%d,e)
            chunks.append(f"    assert!({label}({x}) == {expected});")
        chunks.append("}")
    chunks.append("""
#[inline(never)]
fn interleaved(x:u128,y:u128) -> (u128,u128,u128,u128) {
    let a = x / 65536;
    let b = y / 65536;
    let c = a / 256;
    let d = b / 256;
    (c,d,a%256,b%256)
}
#[inline(never)]
fn branches(x:u128, flag:bool) -> (u128,u128) {
    let a = x / 65536;
    if flag { (a/256,a%256) } else { (a, 0) }
}
#[inline(never)]
fn chain(x:u128) -> (u128,u128) {
    let a = x / 65536;
    (a/256,a%256)
}
#[test]
fn test_interleaved() {""")
    for x in xs:
        y = (1<<128)-1-x
        a,b = x//65536,y//65536
        chunks.append(f"    assert!(interleaved({x},{y}) == {(a//256,b//256,a%256,b%256)});")
    chunks.append("}\n#[test]\nfn test_branches() {")
    for x in xs:
        a = x//65536
        chunks.append(f"    assert!(branches({x},true) == {divmod(a,256)});")
        chunks.append(f"    assert!(branches({x},false) == {(a,0)});")
    chunks.append("}\n#[test]\nfn test_chain() {")
    for x in xs:
        chunks.append(f"    assert!(chain({x}) == {divmod(x//65536,256)});")
    chunks.append("}")
    return "\n".join(chunks)+"\n"


bench.source = source
if __name__ == "__main__":
    bench.main()
