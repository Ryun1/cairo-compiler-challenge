"""Direct returns, pair observers, early exits and wide counterexamples."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    chunks=[]
    def test(name,call,expected=None,panic=None):
        chunks.append("#[test]")
        if panic is None:
            expr=f"assert!({call} == {expected});"
        else:
            chunks.append(f"#[should_panic(expected: ('{panic}',))]")
            expr=f"{call};"
        chunks.append(f"fn {name}() {{ {expr} }}")
    def bounds(ty):
        w=int(ty[1:])
        return (-(1<<(w-1)),(1<<(w-1))-1) if ty[0]=="i" else (0,(1<<w)-1)
    def check(name,call,x):
        if -(1<<127)<=x<1<<127:
            test(name,call,x)
        else:
            test(name,call,panic="i128_mul Overflow")
    for a in ("i8","i16","i32","i64","u32","u64"):
        for b in ("i8","i16","i32","i64","u32","u64"):
            name=f"tail_{a}_{b}"
            chunks.append(f"""#[inline(never)]
fn {name}(x:{a},y:{b})->i128 {{
    let m:i128=x.into(); let n:i128=y.into(); m*n
}}
#[inline(never)]
fn pair_{name}(x:{a},y:{b})->(i128,i128) {{
    let m:i128=x.into(); let n:i128=y.into(); let p=m*n; (p,p)
}}""")
            u,v=bounds(a)
            s,t=bounds(b)
            for j,(x,y) in enumerate([(u,s),(u,t),(v,s),(v,t),(0,t),(v,1)]):
                check(f"direct_{j}_{name}",f"{name}({x},{y})",x*y)
                if 0<=j<2:
                    test(f"observe_{j}_{name}",f"pair_{name}({x},{y})",(x*y,x*y))
    for i,c in enumerate((0,-1,17,-(1<<64),1<<64,(1<<64)+1)):
        name=f"literal_{i}"
        chunks.append(f"""#[inline(never)]
fn {name}(a:i64)->i128 {{
    let x:i128=a.into(); x*({c})
}}""")
        for j,x in enumerate((-(1<<63),-1,0,1,(1<<63)-1)):
            check(f"coefficient_{i}_{j}",f"{name}({x})",x*c)
    chunks.append("""#[inline(never)]
fn choose(a:i32,b:i32,c:i128,abort:bool,wide:bool)->i128 {
    let x:i128=a.into(); let y:i128=b.into();
    if abort {panic_with_felt252('stopped');}
    if wide {return c*y;}
    x*y
}
#[inline(never)]
fn value(a:i32,b:i32)->i128 { let x:i128=a.into(); let y:i128=b.into(); x*y }
#[inline(never)]
fn series(mut rows:Span<(i32,i32)>)->i128 {
    let mut total=0_i128;
    while let Some(row)=rows.pop_front() {
        let (a,b)=*row;
        total+=value(a,b);
    };
    total
}""")
    for i,x in enumerate((-(1<<127),0,(1<<127)-1)):
        for j,y in enumerate((-1,0,2)):
            call=f"choose(12,{y},{x},"
            test(f"interrupt_{i}_{j}",call+"true,true)",panic="stopped")
            check(f"wide_{i}_{j}",call+"false,true)",x*y)
            check(f"narrow_{i}_{j}",call+"false,false)",12*y)
    for n in (0,1,2,8,32,96,256):
        rows=[(i*123-2004,i*9-103) for i in range(n)]
        test(f"series_{n}",f"series(array!{rows}.span())",sum(x*y for x,y in rows))
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
