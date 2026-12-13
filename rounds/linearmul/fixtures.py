"""Cancel products only when original signed arithmetic permits the path."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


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
    for k in (16,32,64,128):
        t=f"i{k}"
        s=f"i{k//2}"
        lo=-(1<<(k-1))
        hi=-lo-1
        l=-(1<<(k//2-1))
        h=-l-1
        for name,expr,formula in [
            ("same","x*y-u*v+u*v",lambda x,y,u,v: (x*y-u*v, x*y)),
            ("swapped","x*y-u*v+v*u",lambda x,y,u,v: (x*y-u*v,x*y)),
            ("outer","v*u+(y*x-u*v)",lambda x,y,u,v: (y*x-u*v, y*x)),
            ("repeat","x*y-u*u+u*u",lambda x,y,u,v: (x*y-u*u, x*y)),
            ("reversed","u*v-(u*v-x*y)",lambda x,y,u,v: (u*v-x*y,x*y)),
            ("wrong","x*y-u*v+u*y",lambda x,y,u,v: (x*y-u*v,x*y-u*v+u*y)),
            ("prefix","x*y+u*v-u*v",lambda x,y,u,v: (x*y+u*v,x*y)),
            ("sibling","x*y-u*v+x*y",lambda x,y,u,v: (x*y-u*v,x*y-u*v+x*y)),
            ("difference","x*y-u*v-y*x",lambda x,y,u,v: (x*y-u*v,-u*v)),
            ("branch","(if p {x*y-u*v} else {x*v})+v*u",lambda x,y,u,v: (x*y-u*v,x*y)),
        ]:
            fn=f"{name}_{t}"
            args=f"a:{s},b:{s},c:{s},d:{s}"
            if name=="branch":
                args+=",p:bool"
            chunks.append(f"""#[inline(never)]
fn {fn}({args})->({t},{t}) {{
    let x:{t}=a.into(); let y:{t}=b.into(); let u:{t}=c.into(); let v:{t}=d.into();
    let ans={expr};
    (ans,x*u+y*v)
}}""")
            inputs=[(l,l,l,l),(h,h,h,h),(l,h,l,h),(h,l,h,h),(l,h,l,l),(l,l,l,h),
                    (l,l,h,l),(h,l,l,l),(0,0,0,0),(7,5,-13,17),(h,0,l,1),(-1,1,l,h)]
            for j,(x,y,u,v) in enumerate(inputs):
                for flag in ((True,False) if name=="branch" else (True,)):
                    prefix,result=formula(x,y,u,v) if flag else (x*v,x*v+u*v)
                    panic=None
                    last=x*u+y*v
                    for value,op in [(prefix,"add" if name=="prefix" else "sub"),
                                     (result,"sub" if name in ("reversed","difference","prefix") else "add"),
                                     (last,"add")]:
                        if not lo<=value<=hi:
                            panic=f"{t}_{op} "+("Overflow" if value>hi else "Underflow")
                            break
                    extra=(","+str(flag).lower()) if name=="branch" else ""
                    test(f"t_{fn}_{j}_{int(flag)}",f"{fn}({x},{y},{u},{v}{extra})",(result,last),panic)
    chunks.append("""#[inline(never)]
fn batch(mut rows:Span<(i64,i64,i64,i64)>)->(i128,i128,Array<i128>) {
    let mut before=0_i128;
    let mut after=0_i128;
    let mut history=array![];
    while let Some(row)=rows.pop_front() {
        let (a,b,c,d)=*row;
        let x:i128=a.into(); let y:i128=b.into(); let u:i128=c.into(); let v:i128=d.into();
        let net=x*y-u*v;
        history.append(net);
        before+=net+v*u;
        after+=net;
    };
    (before,after,history)
}""")
    for n in (0,1,2,8,32,96,256):
        rows=[(i*9-800,i*3+8,i*2-79,i-97) for i in range(n)]
        gross=sum(a*b for a,b,_,_ in rows)
        log=[a*b-c*d for a,b,c,d in rows]
        test(f"batch_{n}",f"batch(array!{rows}.span())",f"({gross},{sum(log)},array!{log})")
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
