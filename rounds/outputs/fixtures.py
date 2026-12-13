"""Independent quotients, remainders and three ordered bitwise results."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    code = []
    for width in (8,16,32,64,128):
        t=f"u{width}"
        maxint=2**width-1
        data=[(0,1),(maxint,1),(maxint,maxint),(maxint-3,7),(2**(width-1),253),(67,251)]
        code.append(f"""
#[inline(never)]
fn split_{t}(x:{t}, y:NonZero<{t}>) -> ({t},{t}) {{
    let (q,_) = core::integer::{t}_safe_divmod(x,y);
    let (_,r) = core::integer::{t}_safe_divmod(x,y);
    (q,r)
}}
#[inline(never)]
fn bits_{t}(x:{t}, y:{t}) -> ({t},{t},{t}) {{
    (x & y, y ^ x, x | y)
}}
#[inline(never)]
fn constant_{t}(x:{t}) -> ({t},{t}) {{
    (x / 17, x % 17)
}}
""")
        for kind in ("split","bits","constant"):
            code += ["#[test]",f"fn test_{kind}_{t}() {{"]
            for x,y in data:
                inputs,expected={"split":(f"{x}, {y}_{t}.try_into().unwrap()",divmod(x,y)),
                                 "bits":(f"{x}, {y}",(x&y,x^y,x|y)),
                                 "constant":(str(x),divmod(x,17))}[kind]
                code.append(f"    assert!({kind}_{t}({inputs}) == {expected});")
            code.append("}")
    code.append("""
#[inline(never)]
fn branch(x:u32, y:u32, flag:bool) -> (u32,u32) {
    let a = if flag { x & y } else { 17 };
    (a, y ^ x)
}
#[inline(never)]
fn across(x:u32, y:u32, flag:bool) -> (u32,u32) {
    let a = y | x;
    let b = if flag { x & y } else { 17 };
    (a,b)
}
#[test]
fn dominance() {
    assert!(branch(7,10,true)==(2,13));
    assert!(branch(7,10,false)==(17,13));
    assert!(across(7,10,true)==(15,2));
    assert!(across(7,10,false)==(15,17));
}
#[inline(never)]
fn mixed(x:u64, y:u64, z:u64) -> (u64,u64,u64,u64) {
    (x & y, x ^ z, x / 17, x % 19)
}
#[test]
fn mismatches() { assert!(mixed(52,15,1) == (4,53,3,14)); }
#[inline(never)]
fn ordered(x:u32,y:u32) -> Array<u32> {
    let mut result = array![x & y];
    result.append(y ^ x);
    result.append(x | y);
    result
}
#[test]
fn order() { assert!(ordered(13,19)==array![1,30,31]); }
#[inline(never)]
fn fallible(x:u32,y:u32) -> (u32,u32) { (x/y,x%y) }
#[test]
#[should_panic]
fn zero() { fallible(17,0); }
#[test]
fn dynamic() { assert!(fallible(37,5)==(7,2)); }
#[inline(never)]
fn very_wide(x:u256,y:u256) -> (u256,u256) { (x/y,x%y) }
#[test]
fn wide() {
    assert!(very_wide(0x100000000000000000000000000000001,2)
        == (0x80000000000000000000000000000000,1));
}
#[inline(never)]
fn signed(x:i32,y:i32) -> (i32,i32) { (x/y,x%y) }
#[test]
fn signed_case() { assert!(signed(37,5)==(7,2)); }
""")
    return "\n".join(code)+"\n"


bench.source = source
if __name__ == "__main__":
    bench.main()
