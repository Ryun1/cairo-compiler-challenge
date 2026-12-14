"""Check original source order for correlated terms and folded literals."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    out=[]
    def test(n,call,want,err):
        out.append("#[test]")
        if err:
            out.append(f"#[should_panic(expected: ('{err}',))]")
            check=f"{call};"
        else:
            check=f"assert!({call}=={want});"
        out.append(f"fn {n}() {{{check}}}")
    for width in (16,32,64,128):
        for kind in ("i","u"):
            t=f"{kind}{width}"
            lo=-(1<<(width-1)) if kind=="i" else 0
            hi=lo+(1<<width)-1
            for name,xs in [
                ("positive",[256,"-a",256,"-a",256,"-a",256]),
                ("negative",[-256,"a",-256,"a",-256,"a",-256]),
                ("distinct",[256,"-a",256,"-b",256,"-c",256]),
                ("twice",[256,"-a",256,"-a",256]),
                ("restore",["a",256,"-a",256]),
                ("pair",["a","b",256,"-a",256,"-b",256]),
                ("triple",["a",256,"-c","a","a",256]),
                ("mixed",[256,"-a",512,"-b",512,"-c",256]),
                ("protected",[254,"-a",256,"-b",256]),
                ("limits",[hi-512,"-a",256,"-b",256]),
                ("overshoot",[hi-256,"-a",257]),
                ("window",[256,"-a"]*15+[256]),
            ]:
                fn=f"{name}_{t}"
                terms=[(str(term).startswith("-"),str(term).lstrip("-")) for term in xs]
                expr="base"+"".join(("-" if neg else "+")+v for neg,v in terms)
                out.append(f"""#[inline(never)]
fn {fn}(base:{t},x:u8,y:u8,z:u8)->{t} {{
    let a:{t}=x.into();let b:{t}=y.into();let c:{t}=z.into();
    let _=(a,b,c);{expr}
}}""")
                for j,(base,a,b,c) in enumerate((
                    (lo,255,255,255),(lo+256,0,17,255),(lo+512,1,23,4),(hi,0,0,0),(hi-255,1,3,5),
                    (hi-256,255,255,255),(hi-512,0,0,0),(hi-1024,17,99,253),(23001,0,255,255),
                    (0,255,1,255),(0,0,0,0),(1,191,178,175))):
                    v=base
                    err=None
                    for neg,s in terms:
                        delta=int(s) if s.isnumeric() else dict(a=a,b=b,c=c)[s]
                        v+=-delta if neg else delta
                        if not lo<=v<=hi:
                            err=t+("_sub " if neg else "_add ")+("Underflow" if v<lo and kind=="i" else "Overflow")
                            break
                    test(f"t_{fn}_{j}",f"{fn}({base},{a},{b},{c})",v,err)
    out.append("""#[inline(never)]
fn meter(rows:Span<(u8,u8,u8)>)->u128 {
    let mut amount:u128=0;
    for row in rows {
        let (a,b,c)=*row;
        amount=mixed_u128(amount,a,b,c);
        amount=positive_u128(amount,c,b,a);
    };
    amount
}""")
    for n in (0,1,2,8,32,96,256):
        rows=[(i,(i*77)%256,(i*121)%256) for i in range(n)]
        want=sum(1536-a-b-c+1024-3*c for a,b,c in rows)
        test(f"meter_{n}",f"meter(array!{rows}.span())",want,None)
    return "\n".join(out)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
