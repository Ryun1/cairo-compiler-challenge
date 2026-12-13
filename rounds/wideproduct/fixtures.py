"""Products with a signed full-width accumulator and observable failure order."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench

L=1<<127


def source():
    chunks=[]
    def test(name,call,expected=None,error=None):
        chunks.append("#[test]")
        if error is not None:
            chunks.append(f"#[should_panic(expected: ('{error}',))]")
            check=f"{call};"
        else:
            check=f"assert!({call} == {expected});"
        chunks.append(f"fn {name}() {{ {check} }}")

    for w in (8,16,32,64):
        lo=-(1<<(w-1))
        hi=-lo-1
        for k in (16,32,64):
            l=-(1<<(k-1))
            h=-l-1
            name=f"pair_{w}_{k}"
            chunks.append(f"""#[inline(never)]
fn {name}(a:i{w},b:i{k},c:i{w},d:i{k},side:bool)->(i128,i128) {{
    let x:i128=a.into(); let y:i128=b.into(); let z:i128=c.into(); let t:i128=d.into();
    let p=if side {{ x*y }} else {{ z*t }};
    let q=z*y;
    (p,p+q)
}}""")
            for i,(a,b,c,d) in enumerate([(lo,l,lo,l),(lo,h,hi,l),(0,0,lo,0),
                                       (hi,h,hi,h),(hi,l,lo,h),(-1,l,hi,-1),(lo,-1,lo,h)]):
                for side in (False,True):
                    p=a*b if side else c*d
                    total=p+c*b
                    test(f"edge_{name}_{i}_{int(side)}",f"{name}({a},{b},{c},{d},{str(side).lower()})",
                         (p,total), None if -L<=total<L else "i128_add Overflow")
        name=f"triple_{w}"
        chunks.append(f"""#[inline(never)]
fn {name}(a:i{w},b:i{w},c:i{w})->i128 {{
    let x:i128=a.into(); let y:i128=b.into(); let z:i128=c.into();
    let p=x*y;
    p*z - p
}}""")
        for i,(a,b,c) in enumerate([(lo,lo,2),(hi,hi,lo),(lo,0,hi),(hi,lo,-1),(lo,lo,-2),(lo,lo,-1),(lo,lo,0)]):
            p=a*b
            error=None
            if not -L<=p*c<L:
                error="i128_mul Overflow"
            elif not -L<=p*c-p<L:
                error="i128_sub Underflow" if p*c-p<0 else "i128_sub Overflow"
            test(f"deep_{w}_{i}",f"{name}({a},{b},{c})",p*c-p,error)
    chunks.append("""#[inline(never)]
fn checked(a:i128,b:i64,c:i64)->i128 {
    let x:i128=b.into(); let y:i128=c.into();
    let p=x*y; let q=a*x; q-p
}
#[inline(never)]
fn log(ref out:Array<i128>, n:i128)->i128 { out.append(n); n }
#[inline(never)]
fn effects(a:i16,b:i16,c:i16,abort:bool)->(i128,i128,i128) {
    let mut out=array![];
    let x:i128=a.into(); let y:i128=b.into(); let z:i128=c.into();
    log(ref out, x);
    let p=x*y;
    if abort { panic_with_felt252('abort'); }
    log(ref out, p);
    let q=p*z;
    (*out.at(0),*out.at(1),q)
}
#[derive(Copy,Drop)]
struct SignedPair { v:i128 }
impl I128Mul of Mul<SignedPair> {
    fn mul(lhs:SignedPair,rhs:SignedPair)->SignedPair { SignedPair{v:lhs.v - rhs.v} }
}
#[inline(never)]
fn custom(a:i16,b:i16)->i128 {
    let x=SignedPair{v:a.into()}; let y=SignedPair{v:b.into()}; (x*y).v
}
#[inline(never)]
fn portfolio(mut rows:Span<(i64,i32,i64,i32)>)->i128 {
    let mut net=0_i128;
    while let Some(row)=rows.pop_front() {
        let (a,b,c,d)=*row;
        let x:i128=a.into(); let y:i128=b.into();
        let z:i128=c.into(); let t:i128=d.into();
        net += x*y-z*t;
    };
    net
}""")
    for i,(a,b,c) in enumerate([(-L,-1,2),(L-1,2,-1),(-L,1,1),(-L,1,-1),(L-1,1,-1),(L-1,0,2)]):
        total=a*b-c*b
        error=None
        if not -L<=a*b<L:
            error="i128_mul Overflow"
        elif not -L<=total<L:
            error="i128_sub Underflow" if total<0 else "i128_sub Overflow"
        test(f"unknown_{i}",f"checked({a},{b},{c})",total,error)
    for i,(a,b,c) in enumerate([(-32768,-32768,32767),(1,-1,0),(0,1,-32768),(32767,-32768,1)]):
        test(f"observe_{i}",f"effects({a},{b},{c},false)",(a,a*b,a*b*c))
        test(f"early_{i}",f"effects({a},{b},{c},true)",error="abort")
        test(f"user_{i}",f"custom({a},{b})",a-b)
    for n in (0,1,2,8,32,96,256):
        rows=[(i*24341-123,71*i-1651,3*i-2051,127*i-8581) for i in range(n)]
        test(f"portfolio_{n}",f"portfolio(array!{rows}.span())",sum(a*b-c*d for a,b,c,d in rows))
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
