"""Simulate original left-to-right arithmetic, preserving exact panic payloads."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


PATTERNS={
    "reverse":"a -a a",
    "refund":"-a a -a",
    "reserve":"a b -a c a",
    "debit":"-a -b a -c -a",
    "replacement":"a b -a -b b a",
    "distinct":"a -b a",
    "partial":"a -a b",
    "over":"a b -b a",
    "cross":"a b -a c -b a b",
    "settle":"a b -a a c -b b",
    "pending":"a b -b -a a b a",
    "extra":"a a -a a -a a c",
    "floor":"a -a 1 -b b 1",
    "long":"a -a "*15+"a",
    "past":"a -a "*16+"a",
}


def source():
    code=[]
    for kind in ('u','i'):
        for bits in (16,32,64,128):
            ty=kind+str(bits)
            low=0 if kind=="u" else -(1<<(bits-1))
            high=low+(1<<bits)-1
            for name,pattern in PATTERNS.items():
                fn=f"{name}_{ty}"
                terms=[(-1 if t.startswith('-') else 1,t.lstrip('-')) for t in pattern.split()]
                expr="base"+"".join(("-" if s<0 else "+")+x for s,x in terms)
                code.append(f"""#[inline(never)]
fn {fn}(base:{ty}, x:u8,y:u8,z:u8)->{ty} {{
    let a:{ty}=x.into();let b:{ty}=y.into();let c:{ty}=z.into();let _=(a,b,c);
    {expr}
}}""")
                cases=[(low,0,0,0),(low,255,254,1),(low+255,255,0,1),(low+1,1,255,2),
                       (high,255,255,0),(high,0,255,0),(high-1,2,255,1),(high-255,255,0,0),
                       (high-511,255,254,253),(512,255,1,254),(0,0,255,0),(1234,3,5,7)]
                for i,(base,a,b,c) in enumerate(cases):
                    call=f"{fn}({base},{a},{b},{c})"
                    value=base
                    code.append("#[test]")
                    for sign,t in terms:
                        value+=sign*dict(a=a,b=b,c=c).get(t,1)
                        if not low<=value<=high:
                            msg=ty+("_sub" if sign<0 else "_add")
                            msg+=" Underflow" if kind=="i" and value<low else " Overflow"
                            code.append(f"#[should_panic(expected: ('{msg}',))]")
                            body=call+";"
                            break
                    else:
                        body=f"assert!({call}=={value});"
                    code.append(f"fn case_{fn}_{i}(){{{body}}}")
    code.append("""use core::num::traits::{CheckedAdd, CheckedSub};
#[inline(never)]
fn tagged(base:u64,x:u8,y:u8)->u64 {
    let a:u64=x.into();let b:u64=y.into();
    base.checked_add(a).expect('reserve').checked_sub(a).expect('reverse')
        .checked_add(a).expect('settle').checked_add(b).expect('fee')
}
#[test]
#[should_panic(expected: ('reserve',))]
fn first(){tagged(18446744073709551615,1,1);}
#[test]
#[should_panic(expected: ('fee',))]
fn last(){tagged(18446744073709551614,1,1);}
#[inline(never)]
fn partial(base:u64,x:u8)->(u64,u64){
    let a:u64=x.into();
    let held=base+a;
    (held,held-a+a+a)
}
#[test]
fn live(){assert!(partial(9,7)==(16,23));}
#[inline(never)]
fn reconcile(rows:Span<(u8,u8,u8)>)->u128{
    let mut total:u128=0;
    for row in rows {
        let (a,b,c)=*row;
        total=settle_u128(total,a,b,c);
        total=reserve_u128(total,c,a,b);
    };
    total
}""")
    for n in (0,1,2,8,32,96,256):
        rows=[(i,i*143%256,i*43%256) for i in range(n)]
        total=2*sum(sum(r) for r in rows)
        code.append(f"#[test]\nfn ledger_{n}(){{assert!(reconcile(array!{rows}.span())=={total});}}")
    return "\n".join(code)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
