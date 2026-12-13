"""Consumer-side constant divisors, exact failures and untouched runtime denominators."""
from examples import bench

def source():
    code = ["""#[test]
fn round_trip() {
    let raw = array![0_u8, 255, 128, 1, 64, 127];
    let mut message: ByteArray = "";
    for byte in raw.span() {
        message.append_byte(*byte);
    };
    assert!(message.len() == 6);
    assert!(message.at(0) == Some(0));
    assert!(message.at(1) == Some(255));
    assert!(message.at(2) == Some(128));
}
#[inline(never)]
fn checked(x:u64, d:u64) -> (u64,u64) {
    let nz:NonZero<u64> = d.try_into().expect('bad denominator');
    let known:u64 = nz.into();
    (x/known,x%known)
}
#[test]
#[should_panic(expected: ('bad denominator',))]
fn zero() { checked(17,0); }
#[test]
fn dynamic_projection() {
    assert!(checked(17,3) == (5,2));
    assert!(checked(17,20) == (0,17));
}
#[inline(never)]
fn choose(x:u64, b:bool) -> u64 {
    let a:NonZero<u64> = 3600;
    let c:NonZero<u64> = 60;
    let d:u64 = if b { a.into() } else { c.into() };
    x/d
}
#[test]
fn different_denominators() {
    assert!(choose(3600,true)==1);
    assert!(choose(3600,false)==60);
}
#[inline(never)]
fn sign(value:i64) -> ByteArray { format!("{}",value) }
#[test]
fn signed_edges() {
    assert!(sign(-9223372036854775808) == "-9223372036854775808");
    assert!(sign(9223372036854775807) == "9223372036854775807");
}
"""]
    for name,bits,d,out in (("seconds",64,60,8),("basis_points",128,10000,16),
                             ("unpack",32,256,8),("digit",32,10,8),
                             ("upper_limit",128,2**128-1,128)):
        code.append(f"""#[inline(never)]
fn {name}(x:u{bits}) -> (u{bits},u{out}) {{
    let nonzero: NonZero<u{bits}> = {d};
    let denominator:u{bits}=nonzero.into();
    let q=x/denominator;
    let r=x%denominator;
    (q,{"r" if out==bits else "r.try_into().unwrap()"})
}}
#[test]
fn {name}_examples() {{""")
        for x in sorted({0,1,d-1,d,min(d+1,2**bits-1),2**bits-1}):
            code.append(f"    assert!({name}({x})==({x//d},{x%d}));")
        code.append("}")
    return "\n".join(code)+"\n"


if __name__ == "__main__":
    bench.source=source
    bench.main()
