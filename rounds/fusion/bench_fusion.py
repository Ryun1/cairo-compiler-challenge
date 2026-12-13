"""Checked accumulations with opaque inputs, exact failures and visible prefixes."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench

WIDTHS=(8,16,32,64)
LENGTHS=(2,3,7,15)


def name(op,width,n):
    return f"{op}_{width}_{n}"


def fixture(op,width,n):
    ty=f"u{width}"
    args=[f"x{i}" for i in range(n+1)]
    sign={"add":"+","sub":"-"}[op]
    inputs=", ".join(f"{x}: {ty}" for x in args)
    return f"pub fn {name(op,width,n)}({inputs}) -> {ty} {{ {' {} '.format(sign).join(args)} }}\n"


def invoke(fn,xs):
    return f"{fn}({', '.join(map(str,xs))})"


def source():
    parts = []
    for w in WIDTHS:
        m=2**w-1
        for op in ("add","sub"):
            for n in LENGTHS:
                fn=name(op,w,n)
                parts.append("#[inline(never)]\n"+fixture(op,w,n))
                parts.append(f"#[test]\nfn success_{fn}() {{")
                for x in range(32):
                    xs=[(i+x)%16 for i in range(n)]
                    a=[m-sum(xs),0,x,1][x%4]
                    start,result=(a,a+sum(xs)) if op=="add" else (a+sum(xs),a)
                    parts.append(f"    assert!({invoke(fn,[start,*xs])}=={result});")
                parts.append("}")
                for when,pos in (("first",0),("last",n-1)):
                    args=[m if op=="add" else 0]+[0]*pos+[1]+[m]*(n-pos-1)
                    parts.append(f"""#[test]
#[should_panic(expected: ('u{w}_{op} Overflow',))]
fn {when}_{fn}() {{ {invoke(fn,args)}; }}""")
    parts.append("""
use core::num::traits::OverflowingAdd;
#[inline(never)]
fn payload(x:u8,y:u8,z:u8) -> (u8,u8) {
    let (v, fail) = x.overflowing_add(y);
    if fail {return (1,v);}
    let (w, fail) = v.overflowing_add(z);
    if fail {return (2,w);}
    (0,w)
}
#[inline(never)]
fn distinct(x:u8,y:u8,z:u8) -> u8 {
    let (v, fail) = x.overflowing_add(y);
    if fail {return 7;}
    let (w, fail) = v.overflowing_add(z);
    if fail {return 9;}
    w
}
#[inline(never)]
fn effects(a:u8,b:u8,c:u8,ref log:Array<u8>) -> u8 {
    let (v, fail) = a.overflowing_add(b);
    if fail {return 77;}
    log.append(c);
    let (w, fail) = v.overflowing_add(c);
    if fail {return 77;}
    w
}
#[inline(never)]
fn shared(x:u8,y:u8,z:u8)->(u8,u8) {let p=x+y; (p,p+z)}
#[inline(never)]
fn flipped(a:u8,b:u8,c:u8)->u8 {c-(a-b)}
#[inline(never)]
fn mixed(a:u8,b:u8,c:u8)->u8 {a+b-c}
#[inline(never)]
fn wide(a:u128,b:u128,c:u128)->u128 {a+b+c}
#[test]
fn observable() {
    assert!(payload(254,9,10)==(1,7));
    assert!(payload(250,4,12)==(2,10));
    assert!(payload(1,2,3)==(0,6));
    assert!(distinct(254,9,10)==7);
    assert!(distinct(250,4,12)==9);
    let mut log=array![];
    assert!(effects(255,1,3,ref log)==77);
    assert!(effects(251,1,5,ref log)==77);
    assert!(effects(1,1,7,ref log)==9);
    assert!(log==array![5,7]);
    assert!(shared(10,11,12)==(21,33));
    assert!(flipped(30,20,15)==5);
    assert!(mixed(240,15,55)==200);
    assert!(wide(340282366920938463463374607431768211453,1,1)==340282366920938463463374607431768211455);
}
#[test]
#[should_panic(expected: ('u8_add Overflow',))]
fn cancellation() {mixed(255,2,2);}
#[test]
#[should_panic(expected: ('u8_sub Overflow',))]
fn reverse_underflow() {flipped(10,11,1);}
#[test]
#[should_panic(expected: ('u128_add Overflow',))]
fn wide_overflow() {wide(340282366920938463463374607431768211455,1,0);}
""")
    return "\n".join(parts)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
