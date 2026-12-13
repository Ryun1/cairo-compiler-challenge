"""Checked conversions of field expressions, backed by independent Python integers."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench

CASES=("pack","pair","words","partial","residue","merge","diff","product")


def source():
    parts=["#[inline(never)]\n"+(HERE/(name+".cairo")).read_text() for name in CASES]
    m=2**32-1
    u=2**64-1
    parts.append("""
#[inline(never)]
fn observation(a:u8, b:u8, ref log:Array<felt252>) -> (felt252,Option<u8>,u16) {
    let y=Into::<u8,felt252>::into(a)+Into::<u8,felt252>::into(b);
    log.append(y);
    let z=y.try_into();
    log.append(y*y);
    (y,z,y.try_into().unwrap())
}
#[inline(never)]
fn wide(x:u128,y:u128) -> (u256,Option<u128>) {
    let z=Into::<u128,felt252>::into(x)+Into::<u128,felt252>::into(y);
    (z.into(),z.try_into())
}
#[inline(never)]
fn field(x:felt252) -> Option<u8> {(x+1).try_into()}
#[inline(never)]
fn mixed(x:u32,y:felt252,b:bool)->Option<u64>{
    let z=if b {Into::<u32,felt252>::into(x)*2} else {y};
    z.try_into()
}
#[inline(never)]
fn signed(x:i8)->Option<u8> {(Into::<i8,felt252>::into(x)+1).try_into()}
#[inline(never)]
fn negative(x:u8)->Option<u32> {(Into::<u8,felt252>::into(x)-3).try_into()}
#[inline(never)]
fn shrink(x:u32)->u8 {(Into::<u32,felt252>::into(x)*3).try_into().expect('shrinking')}
#[test]
fn boundaries() {
    assert!(wide(340282366920938463463374607431768211455,1)==(u256{low:0,high:1},None));
    assert!(wide(3,4)==(7,Some(7)));
    assert!(field(-1)==Some(0));
    assert!(field(-2).is_none());
    assert!(field(255).is_none());
    assert!(mixed(42,-1,true)==Some(84));
    assert!(mixed(42,-1,false).is_none());
    assert!(signed(-1)==Some(0));
    assert!(signed(-2).is_none());
    assert!(negative(2).is_none());
    assert!(negative(3)==Some(0));
    assert!(shrink(85)==255);
}
#[test]
#[should_panic(expected: ('shrinking',))]
fn overflow() { shrink(86); }
#[test]
fn shared() {
    let mut log=array![];
    assert!(observation(1,254,ref log)==(255,Some(255),255));
    assert!(observation(1,255,ref log)==(256,None,256));
    assert!(log==array![255,65025,256,65536]);
}
""")
    vectors={k:[] for k in CASES}
    for i in range(64):
        a,b,c,d=[(i*z)&m for z in (0x9e3779b1,0x78f0003,0xa573419,0x5000027)]
        x,y=i*0xbf58476d1ce4e5b9&u,i*0x605cde6ccdf1&u
        if i==1:
            a=b=c=d=m
            x=y=u
        vectors["pack"].append(((a,b),a+(b<<32)))
        vectors["pair"].append(((x,y),x+(y<<64)))
        vectors["words"].append(((a,b,c,d),a+(b<<32)+(c<<64)+(d<<96)))
        vectors["product"].append(((a,b,c),a*b+c))
        vectors["residue"].append(((a,y),(a%(2**25))+((y%128)<<25)))
        r,s=[(a,b%100),(a,b),(m-17,1),(m-16,1)][i%4]
        z=r+s*17
        vectors["partial"].append(((r,s),f"Some({z})" if z<=m else "None"))
    for x in range(256):
        y=(x*37+197)&255
        vectors["diff"].append(((x,y),x+255-y))
        for flag in ("true","false"):
            vectors["merge"].append(((x,y,flag),x+(256*x if flag=="true" else y+5)))
    for name, rows in vectors.items():
        for i in range(0,len(rows),64):
            parts.append(f"#[test]\nfn check_{name}_{i}() {{")
            for args,expected in rows[i:i+64]:
                parts.append(f"    assert!({name}({','.join(map(str,args))})=={expected});")
            parts.append("}")
    return "\n".join(parts)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
