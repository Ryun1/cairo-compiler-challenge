"""Preserve original checked updates, reconstruct their residual from real typed values."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    chunks=[]
    def test(fn,j,args,result,panic=None):
        call=f"{fn}({','.join(str(v).lower() for v in args)})"
        chunks.append("#[test]")
        if panic:
            chunks.append(f"#[should_panic(expected: ('{panic}',))]")
            body=f"{call};"
        else:
            body=f"assert!({call}=={result});"
        chunks.append(f"fn t_{fn}_{j}() {{ {body} }}")

    for k in (16,32,64,128):
        t=f"i{k}"
        s=f"i{k//2}"
        lo=-(1<<(k-1))
        hi=-lo-1
        l=-(1<<(k//2-1))
        h=-l-1
        for name,op,op2,last in (("spread","+","+","-"),("sum","+","-","-"),
                                  ("opposite","-","+","-"),("reverse","-","-","-"),
                                  ("double","+","-","-"),("different","+","+","-"),
                                  ("fence","+","+","-"),("join","+","+","-"),
                                  ("add","+","-","+")):
            fn=f"{name}_{t}"
            base="v" if name=="different" else "b"
            right="x" if name=="double" else "y"
            args=f"b:{t},a:{s}"+("" if name=="double" else f",c:{s}")
            casts=f"let x:{t}=a.into();"+("" if name=="double" else f"let y:{t}=c.into();")
            if name=="different":
                args+=f",v:{t}"
            fence=""
            if name=="fence":
                fence="if p {panic_with_felt252('blocked');}"
            if name in ("fence","join"):
                args+=",p:bool"
            rhs=f"{base}{op2}{right}"
            if name=="join":
                rhs=f"if p {{{rhs}}} else {{y}}"
            if name=="add":
                rhs="y-b"
            chunks.append(f"""#[inline(never)]
fn {fn}({args})->({t},{t},{t}) {{
    {casts}
    let left=b{op}x;
    {fence}
    let right={rhs};
    (left,right,left{last}right)
}}""")
            cases=[(0,l,h),(0,h,l),(0,0,0),(hi,0,1),(hi,1,0),(lo,-1,0),(lo,0,-1),
                   (hi,-1,-2),(lo,1,2),(lo,0,0),(hi,0,0),(5,7,-4),(-13,-17,39)]
            def compute(x,op,y):
                z=x+y if op=="+" else x-y
                return z,None if lo<=z<=hi else f"{t}_{'add' if op=='+' else 'sub'} "+("Overflow" if z>hi else "Underflow")
            for j,(b,x,y) in enumerate(cases):
                for p in ((True,False) if name in ("fence","join") else (False,)):
                    args=[b,x]
                    if name=="double":
                        y=x
                    else:
                        args.append(y)
                    v=b
                    if name=="different":
                        v=hi if b<0 else lo
                        args.append(v)
                    if name in ("fence","join"):
                        args.append(p)
                    left,err=compute(b,op,x)
                    if name=="fence" and p:
                        err=err or "blocked"
                    r,e=compute(v,op2,y)
                    if name=="join" and not p:
                        r,e=y,None
                    if name=="add":
                        r,e=compute(y,"-",b)
                    z,f=compute(left,last,r)
                    test(fn,2*j+int(p),args,(left,r,z),err or e or f)
        fn=f"prices_{t}"
        chunks.append(f"""#[inline(never)]
fn {fn}(b:{t},a:{s},c:{s},d:{s},e:{s})->({t},{t},{t}) {{
    let x:{t}=a.into();let y:{t}=c.into();let z:{t}=d.into();let w:{t}=e.into();
    let left=b+x*y;
    let right=b+z*w;
    (left,right,left-right)
}}""")
        for j,(b,a,c,d,e) in enumerate(((hi,0,0,1,1),(lo,0,1,h,l),(hi,1,1,l,h),
                                        (0,l,l,l,h),(0,l,h,l,l),(0,h,h,l,l),(lo,l,l,l,l),
                                        (lo,l,h,1,1),(100,2,3,-4,5),(hi,h,l,h,l))):
            x,err=compute(b,"+",a*c)
            y,e2=compute(b,"+",d*e)
            v,e3=compute(x,"-",y)
            test(fn,j,[b,a,c,d,e],(x,y,v),err or e2 or e3)
    chunks.append("""#[inline(never)]
fn book(mut snapshots:Span<(i128,i64,i64)>)->Array<(i128,i128,i128)> {
    let mut rows=array![];
    while let Some(row)=snapshots.pop_front() {
        let (b,x,y)=*row;
        rows.append(spread_i128(b,x,y));
    };
    rows
}""")
    for n in (0,1,8,32,96,256):
        vals=[(i*1234567-30000000,i*23-91,157-i*37) for i in range(n)]
        answers=[(b+a,b+c,a-c) for b,a,c in vals]
        chunks.append(f"#[inline(never)]\nfn answer_{n}()->Array<(i128,i128,i128)> {{array!{answers}}}")
        chunks.append(f"#[test]\nfn batch_{n}() {{assert!(book(array!{vals}.span())==answer_{n}());}}")
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
