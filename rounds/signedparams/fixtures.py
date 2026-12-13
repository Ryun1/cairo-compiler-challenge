"""Measure scalar, tuple, struct and nested helper boundaries with retained state."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    chunks=[]
    def test(name,call,value=None,err=None):
        chunks.append("#[test]")
        if err:
            chunks.append(f"#[should_panic(expected: ('{err}',))]")
            code=call+";"
        else:
            code=f"assert!({call}=={value});"
        chunks.append(f"fn {name}() {{ {code} }}")
    for k in (16,32,64,128):
        l=1<<(k-1)
        chunks.append(f"""#[derive(Copy,Drop)]
struct Quote{k} {{ size:i{k}, price:i{k} }}
#[inline(never)]
fn direct{k}(a:i{k},b:i{k},c:i{k},d:i{k})->i{k} {{ a*b-c*d }}
#[inline(never)]
fn quotes{k}(a:Quote{k},b:Quote{k})->i{k} {{ a.size*a.price-b.size*b.price }}
#[inline(never)]
fn pair{k}(a:(i{k},i{k}),b:(i{k},i{k}))->i{k} {{
    let (q,p)=a; let (r,s)=b; q*p-r*s
}}
#[inline(never)]
fn nested{k}(a:i{k},b:i{k},c:i{k},d:i{k})->i{k} {{ direct{k}(a,b,c,d) }}
#[inline(never)]
fn save{k}(a:i{k},b:i{k},c:i{k},d:i{k},ref log:Array<i{k}>)->i{k} {{
    let x=a*b;
    log.append(x);
    let y=c*d;
    log.append(y);
    x-y
}}""")
        for w in (8,16,32,64):
            if w>=k:
                continue
            lo=-(1<<(w-1))
            hi=-lo-1
            for kind,expr in [
                ("direct",f"direct{k}(a,b,c,d)"),("quotes",f"quotes{k}(Quote{k}{{size:a,price:b}},Quote{k}{{size:c,price:d}})"),
                ("pair",f"pair{k}((a,b),(c,d))"),("nested",f"nested{k}(a,b,c,d)"),
                ("repeat",f"direct{k}(a,b,a,b)+direct{k}(a,b,c,d)"),
                ("save",f"save{k}(a,b,c,d,ref log)")]:
                name=f"cross_{kind}_{w}_{k}"
                ret=f"i{k}"
                if kind=="save":
                    ret=f"(i{k},i{k},i{k},u32)"
                    expr=f"let mut log=array![]; let net={expr}; (net,*log.at(0),*log.at(1),log.len())"
                chunks.append(f"""#[inline(never)]
fn {name}(x:i{w},y:i{w},z:i{w},t:i{w})->{ret} {{
    let a:i{k}=x.into(); let b:i{k}=y.into();
    let c:i{k}=z.into(); let d:i{k}=t.into(); {expr}
}}""")
                for j,(a,b,c,d) in enumerate([(lo,lo,hi,lo),(hi,hi,hi,hi),(lo,hi,lo,lo),(hi,0,lo,-1),(0,0,0,0)]):
                    v=a*b-c*d
                    assert -l<=v<l
                    value=(v,a*b,c*d,2) if kind=="save" else v
                    test(f"edge_{j}_{name}",f"{name}({a},{b},{c},{d})",value)
        for j,(a,b,c,d,e) in enumerate([
            (-l,-1,0,0,"mul Overflow"),(0,0,l-1,2,"mul Overflow"),
            (-l,1,1,1,"sub Underflow"),(l-1,1,-1,1,"sub Overflow"),(-l,1,-l,1,None)]):
            test(f"preserve_{k}_{j}",f"direct{k}({a},{b},{c},{d})",a*b-c*d,None if not e else f"i{k}_{e}")
    chunks.append("""#[inline(never)]
fn settle(mut items:Span<(i32,i32,i32,i32)>)->i128 {
    let mut total=0_i128;
    while let Some(row)=items.pop_front() {
        let (a,b,c,d)=*row;
        total+=direct128(a.into(),b.into(),c.into(),d.into());
    };
    total
}""")
    for n in (0,1,2,8,32,96,256):
        rows=[(i*1001-71119,43*i-1277,873*i-77,101*i-4012) for i in range(n)]
        test(f"settle_{n}",f"settle(array!{rows}.span())",sum(a*b-c*d for a,b,c,d in rows))
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
