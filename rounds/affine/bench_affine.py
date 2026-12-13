"""Independent values, checked failures and complete shared-result observations."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench

PROGRAMS = {
    "translate":lambda x:x+2090,
    "scale":lambda x:165*x,
    "cancel":lambda x:x,
    "index":lambda x:x*32,
    "clip":lambda x:0 if x<100 else x-60,
    "stride":lambda x:55*x+424,
    "reverse":lambda x:0 if x<10 else x*4-37,
    "guarded":lambda x:x+48 if x<10 else x+87 if x<36 else 0,
}


def fixture(name):
    return (HERE if name!="guarded" else HERE.parent/"partition")/(name+".cairo")


def source():
    pieces=["#[inline(never)]\n"+fixture(name).read_text() for name in PROGRAMS]
    pieces.append("""
#[inline(never)]
fn shared(x:u8) -> (u32,u32,u32) {
    let a:u32=x.into();
    let b=a+75;
    let c=b*12;
    (b,c,c+7-3)
}
#[inline(never)]
fn log(x:u8,ref buf:Array<u32>) -> u32 {
    let a:u32=x.into();
    let b=a+75;
    buf.append(b);
    let c=b*12;
    buf.append(c);
    c+7-3
}
#[test]
fn effects() {
    let mut buf=array![];
    assert!(log(3,ref buf)==940);
    assert!(log(255,ref buf)==3964);
    assert!(buf==array![78,936,330,3960]);
    assert!(shared(0)==(75,900,904));
    assert!(shared(255)==(330,3960,3964));
}
#[inline(never)]
fn plus(x:u8) -> u8 { x + 200 - 200 }
#[inline(never)]
fn minus(x:u8) -> u8 { x - 100 + 100 }
#[inline(never)]
fn times(x:u8) -> u8 { x * 3 - 200 }
#[test]
#[should_panic(expected: ('u8_add Overflow',))]
fn overflow() { plus(56); }
#[test]
#[should_panic(expected: ('u8_sub Overflow',))]
fn underflow() { minus(99); }
#[test]
#[should_panic(expected: ('u8_mul Overflow',))]
fn product_overflow() { times(86); }
#[inline(never)]
fn ceiling(x:u8) -> u128 {
    let a:u128=x.into();
    a+340282366920938463463374607431768211200-100
}
#[test]
fn edges() {
    assert!(plus(55)==55);
    assert!(minus(100)==100);
    assert!(times(85)==55);
    assert!(ceiling(0)==340282366920938463463374607431768211100);
    assert!(ceiling(255)==340282366920938463463374607431768211355);
}
""")
    for name,spec in PROGRAMS.items():
        for lo in range(0,256,64):
            pieces.append(f"#[test]\nfn {name}_{lo}() {{")
            for x in range(lo,lo+64):
                pieces.append(f"    assert!({name}({x}) == {spec(x)});")
            pieces.append("}")
    return "\n".join(pieces)+"\n"


bench.source=source
review=bench.review
if __name__=="__main__":
    bench.main()
