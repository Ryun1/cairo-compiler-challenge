"""Non-inlined helpers with an independent check of every result and log item."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def terms(a,b,c,d):
    return a*b-c*d,a+b+c+d,b*c-a*d,b*d-c*a,a*b-c*d+c*d,a*c+b*d


def source():
    chunks=[]
    fs=("flat","tuple","nested","logged","mixed")
    for k in (32,64,128):
        ty=f"i{k}"
        result="("+",".join([ty]*6)+")"
        chunks.append(f"""#[derive(Copy,Drop)]
struct Row{k} {{left:({ty},{ty}),right:({ty},{ty})}}""")
        for kind in fs:
            name=f"{kind}{k}"
            args=f"a:{ty},b:{ty},c:{ty},d:{ty}"
            unpack=""
            inputs="a.into(),b.into(),c.into(),d.into()"
            init=finish=""
            ret=result
            if kind=="tuple":
                args=f"p:({ty},{ty},{ty},{ty})"
                unpack="let (a,b,c,d)=p;"
                inputs=f"({inputs})"
            elif kind=="nested":
                args=f"row:Row{k}"
                unpack="let (a,b)=row.left; let (c,d)=row.right;"
                inputs=f"Row{k}{{left:(a.into(),b.into()),right:(c.into(),d.into())}}"
            elif kind=="logged":
                args+=f",ref log:Array<{ty}>"
                inputs+=",ref log"
                init="let mut log=array![];"
                unpack="log.append(a*b); log.append(c*d);"
                finish="(v,*log.at(0),*log.at(1),log.len())"
                ret=f"({result},{ty},{ty},u32)"
            elif kind=="mixed":
                inputs="a,b.into(),c.into(),d.into()"
            chunks.append(f"""fn {name}({args})->{result} {{
    {unpack}
    (a*b-c*d,a+b+c+d,b*c-a*d,b*d-c*a,a*b-c*d+c*d,a*c+b*d)
}}""")
            for w in (8,16,32):
                if 2*w>k:
                    continue
                arg0=ty if kind=="mixed" else f"i{w}"
                wrap=f"wrap_{name}_{w}"
                chunks.append(f"""#[inline(never)]
fn {wrap}(a:{arg0},b:i{w},c:i{w},d:i{w})->{ret} {{
    {init}
    let v={name}({inputs}); {finish or 'v'}
}}""")
                lo=-(1<<(w-1))
                hi=-lo-1
                for j,xs in enumerate([(lo,lo,hi,lo),(hi,hi,hi,hi),(0,0,0,0),
                                       (lo,-1,0,hi),(-1,lo,lo,hi),(11,-17,3,12)]):
                    value=terms(*xs)
                    assert all(-(1<<(k-1))<=x<(1<<(k-1)) for x in value)
                    if kind=="logged":
                        a,b,c,d=xs
                        value=(value,a*b,c*d,2)
                    chunks.append(f"#[test]\nfn ex{j}_{wrap}() {{assert!({wrap}{xs}=={value});}}")
                if kind=="mixed":
                    chunks.append(f"""#[test]
#[should_panic(expected: ('i{k}_mul Overflow',))]
fn fail_{wrap}() {{ {wrap}({-(1<<(k-1))},-1,1,1); }}""")
    chunks.append("""fn recurrence(a:i128,b:i128,c:i128,d:i128,n:u32)->i128 {
    if n==0 {return 0;}
    let t=a*b-c*d;
    recurrence(a,b,c,d,n-1)+t
}
#[inline(never)]
fn roll(a:i32,b:i32,c:i32,d:i32,n:u32)->i128 {
    recurrence(a.into(),b.into(),c.into(),d.into(),n)
}
#[inline(never)]
fn exposures(mut events:Span<(i32,i32,i32,i32)>)->i128 {
    let mut total=0_i128;
    while let Some(row)=events.pop_front() {
        let (a,b,c,d)=*row;
        let (v,w,x,y,z,t)=flat128(a.into(),b.into(),c.into(),d.into());
        total+=v+w+x+y+z+t;
    };
    total
}""")
    for n in (0,1,2,8,32,96,256):
        chunks.append(f"#[test]\nfn roll_{n}() {{ assert!(roll(1,2,3,4,{n})=={-10*n}); }}")
        rows=[(i*1001-71119,43*i-1277,873*i-77,101*i-4012) for i in range(n)]
        total=sum(sum(terms(*row)) for row in rows)
        chunks.append(f"#[test]\nfn exposures_{n}() {{assert!(exposures(array!{rows}.span())=={total});}}")
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
