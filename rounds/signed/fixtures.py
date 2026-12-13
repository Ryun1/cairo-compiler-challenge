"""Signed arithmetic reference, narrowing, two failure arms, and per-record work."""
from itertools import combinations
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench

PAIRS=tuple(combinations((8,16,32,64,128),2))


def steps(xs,ops,width):
    total=xs[0]
    bound=1<<(width-1)
    for x,op in zip(xs[1:],ops,strict=True):
        total=total+x if op=="+" else total-x
        if not -bound<=total<bound:
            side="Underflow" if total<0 else "Overflow"
            kind="add" if op=="+" else "sub"
            return None,f"i{width}_{kind} {side}"
    return total,None


def source():
    chunks=[]
    def test(name,call,expected,panic=None):
        chunks.append("#[test]")
        if panic:
            chunks.append(f"#[should_panic(expected: ('{panic}',))]")
            code=call+";"
        else:
            code=f"assert!({call}=={expected});"
        chunks.append(f"fn {name}() {{ {code} }}")
    for w,k in PAIRS:
        lo=-(1<<(w-1))
        hi=-lo-1
        for n in (2,4,9,16):
            name=f"delta_{w}_{k}_{n}"
            ops=["-++-"[j%4] for j in range(n-1)]
            args=','.join(f'x{i}:i{w}' for i in range(n))
            decl=' '.join(f'let v{i}:i{k}=x{i}.into();' for i in range(n))
            expr="v0"+''.join(f' {op} v{j}' for j,op in enumerate(ops,1))
            chunks.extend(["#[inline(never)]",f"fn {name}({args})->i{k} {{ {decl} {expr} }}"])
            for label,xs in [
                ("floor",[lo]+[hi if op=="-" else lo for op in ops]),
                ("ceiling",[hi]+[lo if op=="-" else hi for op in ops]),
                ("zero",[0]*n),("alternate",[lo if i%2 else hi for i in range(n)])]:
                test(f"{label}_{name}",f"{name}({','.join(map(str,xs))})",*steps(xs,ops,k))
        bound=1<<(k-1)
        for j,op in enumerate("+-"):
            name=f"edge_{w}_{k}_{j}"
            chunks.extend(["#[inline(never)]",f"""fn {name}(a:i{w},b:i{w},v:i{k},p:i{k})->i{k} {{
                let x:i{k}=a.into(); let y:i{k}=b.into(); let t=x-y;
                (t {op} v) - p
            }}"""])
            # Final subtraction can cancel the faulting operation. It must
            # still be unreachable when that earlier operation overflows.
            for idx,(a,b,v,p) in enumerate([
                (lo,hi,-bound,-bound),(hi,lo,bound-1,bound-1),
                (hi,lo,-bound,0),(lo,hi,bound-1,0),(0,0,-bound,0),
                (hi,lo,0,-bound),(lo,hi,0,bound-1)]):
                test(f"at_{idx}_{name}",f"{name}({a},{b},{v},{p})",*steps([a,b,v,p],"-"+op+"-",k))
    chunks.append("""#[inline(never)]
fn reconcile(mut events:Span<(i16,i16,i16,i16)>)->i64 {
    let mut net=0_i64;
    while let Some(row)=events.pop_front() {
        let (open,close,incoming,outgoing)=*row;
        let a:i64=open.into();
        let b:i64=close.into();
        let c:i64=incoming.into();
        let d:i64=outgoing.into();
        let moved = b - a;
        let expected = c - d;
        net += moved - expected;
    };
    net
}
#[inline(never)]
fn offset(a:i16, b:i16)->i64 {
    let x:i64=a.into();
    let y:i64=b.into();
    127 - x + y - 512
}
#[inline(never)]
fn branched(a:i16,b:i16,which:bool)->i64 {
    let x:i64=a.into(); let y:i64=b.into();
    let change=if which { x-y } else { y-x };
    change + x
}""")
    for i,(x,y) in enumerate([(-32768,32767),(32767,-32768),(0,0),(10,-17)]):
        test(f"adjust_{i}",f"offset({x},{y})",127-x+y-512)
        for z in (False,True):
            test(f"branch_{i}_{int(z)}",f"branched({x},{y},{str(z).lower()})",x+(x-y if z else y-x))
    for n in (0,1,2,8,32,96):
        records=[tuple((i*(61+j*173)+j*23731)%65536-32768 for j in range(4)) for i in range(n)]
        test(f"reconcile_{n}",f"reconcile(array!{records}.span())",sum(b-a-c+d for a,b,c,d in records))
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
