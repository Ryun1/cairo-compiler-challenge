"""Signed linear equalities and failure-order oracle for general checked code."""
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
    for k in (8,16,32,64,128):
        t=f"i{k}"
        lo=-(1<<(k-1))
        hi=-lo-1
        def run(a,b,c,program):
            vals=[a,b,c]
            for left,op,right in program:
                x,y=vals[left],vals[right]
                z=x+y if op=="+" else x-y
                if z<lo or z>hi:
                    return None,f"{t}_{'add' if op=='+' else 'sub'} {'Underflow' if z<lo else 'Overflow'}"
                vals.append(z)
            return tuple(vals[3:]),None
        for label,program in {
            "refund":[(0,"-",1),(3,"+",1)],
            "returning":[(0,"+",1),(3,"-",0)],
            "reverse":[(2,"-",1),(2,"-",3)],
            "grouped":[(1,"+",2),(0,"-",3),(4,"+",1),(5,"+",2)],
            "commuted":[(0,"+",1),(3,"+",2),(2,"+",1),(5,"+",0)],
            "overlap":[(0,"-",1),(2,"-",1),(3,"-",4),(5,"+",2)],
            "duplicates":[(0,"+",1),(3,"+",1),(4,"-",1),(5,"-",1)],
            "distinct":[(0,"-",1),(3,"+",2)],
            "negative":[(0,"-",1),(3,"-",0)]
        }.items():
            name=label+"_"+t
            decl=" ".join(f"let v{i}=v{a}{op}v{b};" for i,(a,op,b) in enumerate(program,3))
            out=",".join(f"v{i}" for i in range(3,3+len(program)))
            chunks.append(f"""#[inline(never)]
fn {name}(v0:{t},v1:{t},v2:{t})->({','.join([t]*len(program))}) {{
    {decl} ({out})
}}""")
            for j,args in enumerate([(lo,1,0),(lo,-1,0),(hi,-1,1),(hi,1,-1),(0,hi,lo),
                                     (1,lo,hi),(hi,hi,hi),(lo,lo,hi),(12,-4,9),(0,0,0),(-73,16,24)]):
                test(f"{name}_{j}",f"{name}{args}",*run(*args,program))
        chunks.append(f"""#[inline(never)]
fn observe_{t}(a:{t},b:{t},c:{t},flag:bool)->({t},{t},{t}) {{
    let mut log=array![];
    let x=a-b;
    log.append(x);
    let y=if flag {{ x }} else {{ c }};
    let z=y+b;
    (z,x+b,*log.at(0))
}}""")
        for j,(a,b,c) in enumerate([(1,1,hi),(-1,-1,lo),(lo,1,hi),(hi,-1,lo),(8,-7,4)]):
            for p in (0,1):
                vals,panic=run(a,b,c,[(0,"-",1),((3 if p else 2),"+",1),(3,"+",1)])
                test(f"effect_{t}_{j}_{p}",f"observe_{t}({a},{b},{c},{str(bool(p)).lower()})",
                     (vals[1],vals[2],vals[0]) if vals else None,panic)
        if k < 32:
            continue
        w=k//2
        h=1<<(w-1)
        ret="("+",".join([t]*6)+")"
        chunks.append(f"""fn terms_{t}(a:{t},b:{t},c:{t},d:{t})->{ret} {{
    (a*b-c*d,a+b+c+d,b*c-a*d,b*d-c*a,a*b-c*d+c*d,a*c+b*d)
}}
#[inline(never)]
fn projected_{t}(a:i{w},b:i{w},c:i{w},d:i{w})->{ret} {{
    terms_{t}(a.into(),b.into(),c.into(),d.into())
}}""")
        for j,(a,b,c,d) in enumerate([(-h,-h,-h,-h),(h-1,-h,-h,h-1),(7,5,-13,17),(0,0,0,0)]):
            expected=(a*b-c*d,a+b+c+d,b*c-a*d,b*d-c*a,a*b,a*c+b*d)
            test(f"half_{t}_{j}",f"projected_{t}({a},{b},{c},{d})",expected,
                 f"{t}_add Overflow" if expected[-1]>hi else None)
    chunks.append("""#[inline(never)]
fn statement(mut rows:Span<(i128,i128,i128)>)->(i128,i128) {
    let mut holds=0_i128;
    let mut posted=0_i128;
    while let Some(row)=rows.pop_front() {
        let (gross,fee,reserve)=*row;
        let net=gross-(fee+reserve);
        holds+=net;
        posted+=net+reserve+fee;
    };
    (holds,posted)
}""")
    for n in [0,1,2,8,32,96,256]:
        rows=[(i*303-300,7+i,50-i) for i in range(n)]
        test(f"ledger_{n}",f"statement(array!{rows}.span())",
             (sum(x-y-z for x,y,z in rows),sum(x for x,_,_ in rows)))
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
