"""Multiple signed exits, transitive returns, mutation and blocked paths."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    chunks=[]
    def test(name,call,expected=None,failure=None):
        chunks.append("#[test]")
        if failure is None:
            body=f"assert!({call}=={expected});"
        else:
            chunks.append(f"#[should_panic(expected: ('{failure}',))]")
            body=f"{call};"
        chunks.append(f"fn {name}() {{ {body} }}")
    for w,t in [(8,16),(8,32),(16,32),(16,64),(32,64),(32,128),(64,128)]:
        l=-(1<<(w-1))
        h=-l-1
        k=-(1<<(t-1))
        label=f"{w}_{t}"
        chunks.append(f"""#[inline(never)]
fn select_{label}(x:i{w},p:bool)->i{t} {{
    if p {{return x.into();}};
    -7
}}
#[inline(never)]
fn relay_{label}(x:i{w},p:bool)->i{t} {{select_{label}(x,p)}}
#[inline(never)]
fn conditional_{label}(x:i{w},y:i{w},p:bool,q:bool)->i{t} {{
    let a=if p {{x.into()}} else {{y.into()}};
    if q {{return a;}}
    12
}}
#[inline(never)]
fn unrestricted_{label}(x:i{w},y:i{t},p:bool)->i{t} {{
    if p {{return x.into();}} y
}}
#[inline(never)]
fn observed_{label}(x:i{w},p:bool,ref log:Array<i{w}>)->i{t} {{
    log.append(x);
    if p {{return x.into();}};
    -10
}}
#[inline(never)]
fn read_{label}(x:i{w},p:bool,y:i{w})->(i{t},i{t},i{w},u32) {{
    let mut log=array![];
    let a=observed_{label}(x,p,ref log);
    let b:i{t}=y.into();
    (a,a*b,*log.at(0),log.len())
}}
#[inline(never)]
fn weight_{label}(x:i{w},y:i{w},p:bool,q:bool)->(i{t},i{t},i{t}) {{
    let a=relay_{label}(x,p);
    let b=conditional_{label}(x,y,p,q);
    (a,b,a*b)
}}
#[inline(never)]
fn maybe_{label}(x:i{w},y:i{t},p:bool)->i{t} {{
    let z=unrestricted_{label}(x,y,p);
    let a:i{t}=x.into();
    z+a
}}""")
        for j,(a,b) in enumerate([(l,h),(h,l),(h,h),(l,l),(-1,1),(0,0)]):
            for p in (0,1):
                x=a if p else -10
                flag=str(bool(p)).lower()
                test(f"state_{label}_{j}_{p}",f"read_{label}({a},{flag},{b})",(x,x*b,a,1))
                x=a if p else -7
                for q in (0,1):
                    y=(a if p else b) if q else 12
                    test(f"calc_{label}_{j}_{p}_{q}",f"weight_{label}({a},{b},{flag},{str(bool(q)).lower()})",(x,y,x*y))
        for j,(a,y,flag) in enumerate([(1,-k-1,False),(-1,k,False),(l,k,True),(h,-k-1,True),(0,k,False)]):
            v=a+(a if flag else y)
            side=None if k<=v<-k else "Underflow" if v<k else "Overflow"
            test(f"preserve_{label}_{j}",f"maybe_{label}({a},{y},{str(flag).lower()})",v,
                 None if not side else f"i{t}_add {side}")
    chunks.append("""#[inline(never)]
fn annual(a:i16,b:i32,band:u8)->i128 {
    match band { 0=>a.into(), 1=>b.into(), 2=>-1000, _=>1000 }
}
#[inline(never)]
fn accrual(mut rows:Span<(i16,i32,u8,i32)>)->i128 {
    let mut total=0_i128;
    while let Some(row)=rows.pop_front() {
        let (a,b,band,delta)=*row;
        let x=annual(a,b,band);
        let y:i128=delta.into();
        total+=x*y;
    };
    total
}""")
    for n in (0,1,2,8,32,96,256):
        rows=[(i*101-12578,i*911-6506,i%4,i*113-17777) for i in range(n)]
        value=sum((a,b,-1000,1000)[band]*delta for a,b,band,delta in rows)
        test(f"accrual_{n}",f"accrual(array!{rows}.span())",value)
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
