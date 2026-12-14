"""Known and live negated conditions, observable writes and counterexamples."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    out=[]
    for signed in (True,False):
        for bits in (8,16,32,64,128):
            ty=("i" if signed else "u")+str(bits)
            lo=-(1<<(bits-1)) if signed else 0
            hi=lo+(1<<bits)-1
            values=[(lo,lo,hi),(hi,hi,lo),(0,0,0),(1,2,0),(2,1,1),(lo,hi,lo),
                    (hi,lo,hi),(1,1,0),(1,1,2),(lo,0,1),(hi,1,0),(2,1,2)]
            for kind,cond in (("same","a!=b"),("unknown","a!=c"),("shared","a!=b")):
                name=kind+"_"+ty
                out.append(f"""#[inline(never)]
fn {name}(a:{ty},b:{ty},c:{ty})->(Array<{ty}>,bool){{
    let mut xs=array![c];
    let m=if a<b {{a}} else {{b}};
    if m<a {{return (xs,false);}}
    let different={cond.replace('b','m')};
    if different {{xs.append(b);}} else {{xs.append(a);}}
    (xs,{'different' if kind=='shared' else 'true'})
}}""")
                for i,(a,b,c) in enumerate(values):
                    m=min(a,b)
                    different=a!=(c if kind=="unknown" else m)
                    xs=[c] if m<a else [c,b if different else a]
                    result=m==a and (kind!="shared" or different)
                    out.append(f"#[test]\nfn t_{name}_{i}(){{assert!({name}({a},{b},{c})==(array!{xs},{str(result).lower()}));}}")
    out.append("""#[inline(never)]
fn audit(mut rows: Span<(u64,u64)>)->Array<u64>{
    let mut out=array![];
    while let Some(row)=rows.pop_front(){
        let (amount,limit)=*row;
        let assigned=if amount<limit {amount} else {limit};
        if assigned<amount {continue;}
        if assigned!=amount {panic_with_felt252('mismatch');}
        out.append(assigned);
    };
    out
}""")
    for n in (0,1,2,8,32,64,128,256):
        rows=[(i*13%97,i*73%173) for i in range(n)]
        result=[a for a,b in rows if a<=b]
        out.append(f"#[test]\nfn audit_{n}(){{assert!(audit(array!{rows}.span())==array!{result});}}")
    return "\n".join(out)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
