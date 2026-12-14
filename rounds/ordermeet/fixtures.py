"""Compare partial direct and all-path facts, including ties and independent inputs."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    out=[]
    for k in ("u","i"):
        for n in (8,16,32,64,128):
            ty=k+str(n)
            lo=0 if k=="u" else -(1<<(n-1))
            hi=lo+(1<<n)-1
            pts=[(lo,lo,lo),(hi,hi,hi),(lo,hi,lo),(hi,lo,hi),(lo,hi,hi),(hi,lo,lo),
                 (0,2,1),(1,0,2),(2,0,1),(2,1,0),(0,1,2),(1,2,0),
                 (3,3,0),(3,1,3),(0,1,0),(1,0,0)]
            def check(name,body,oracle):
                fn=f"{name}_{ty}"
                out.append(f"#[inline(never)]\nfn {fn}(a:{ty},b:{ty},c:{ty})->{ty}{{{body}}}")
                for i,(a,b,c) in enumerate(pts):
                    v=oracle(a,b,c)
                    call=f"{fn}({a},{b},{c})"
                    out.append("#[test]")
                    if isinstance(v,str):
                        out.append(f"#[should_panic(expected: ('{v}',))]")
                        out.append(f"fn case_{fn}_{i}(){{{call};}}")
                    else:
                        out.append(f"fn case_{fn}_{i}(){{assert!({call}=={v});}}")
            for name,op,choose in (("low","<",min),("high",">",max)):
                pick=f"let m=if a{op}b {{a}} else {{b}};"
                early=f"if m{op}a {{return c;}}"
                good=lambda a,b,c:b if choose(a,b)==a else c
                check(name,pick+early+"if m!=a {panic_with_felt252('wrong');} b",good)
                check(name+"rev",pick+early+"if a==m {b} else {panic_with_felt252('wrong');}",good)
                check(name+"tie",pick+"if a==m {b} else {c}",good)
                check(name+"other",pick+f"if m{op}c {{return c;}} if a!=m {{panic_with_felt252('cap');}} b",
                    lambda a,b,c:c if choose(choose(a,b),c)!=c else b if a==choose(a,b) else "cap")
                check(name+"fork",f"let m=if a{op}b {{a}} else {{c}};"+early+"if m==a {b} else {panic_with_felt252('input');}",
                    lambda a,b,c:b if choose(a,b)!=b or a==c else c if choose(c,a)!=a else "input")
                check(name+"nested",pick+f"let z=if m{op}c {{m}} else {{c}}; if z{op}a {{return c;}} if a==z {{b}} else {{panic_with_felt252('bad');}}",
                    lambda a,b,c:b if choose(a,b,c)==a else c)
    out.append("""#[inline(never)]
fn settle(mut orders:Span<(u64,u64)>)->(u128,u32){
    let mut total:u128=0;
    let mut denied:u32=0;
    while let Some(row)=orders.pop_front(){
        let (wanted,limit)=*row;
        let held=if wanted<limit {wanted} else {limit};
        if held<wanted {denied+=1;continue;}
        if held!=wanted {panic_with_felt252('amount');}
        total+=held.into();
    };
    (total,denied)
}""")
    for n in (0,1,2,8,32,96,256):
        rows=[(i*13%97,i*73%173) for i in range(n)]
        amount=sum(a for a,b in rows if a<=b)
        denied=sum(a>b for a,b in rows)
        out.append(f"#[test]\nfn fees_{n}(){{assert!(settle(array!{rows}.span())==({amount},{denied}));}}")
    return "\n".join(out)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
