"""Compare host order against the actual path selected by the compiled program."""
from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    src=[]
    for bits in (8,16,32,64,128):
        for kind in ("u","i"):
            t=f"{kind}{bits}"
            low=0 if kind=="u" else -(1<<(bits-1))
            high=low+(1<<bits)-1
            points=[(low,low,low),(high,high,high),(low,high,low),(high,low,high),
                    (high,low,0),(low,high,high),(1,0,2),(0,1,2),(2,1,0),(1,2,0),
                    (0,2,1),(2,0,1),(2,2,0),(2,0,2),(0,2,2)]
            def check(tag,inputs,body,oracle):
                fn=f"{tag}_{t}"
                args=",".join(f"{v}:{t}" for v in inputs)
                src.append(f"#[inline(never)]\nfn {fn}({args})->bool{{{body}}}")
                seen=set()
                for i,p in enumerate(points):
                    values=p[:len(inputs)]
                    if values in seen:
                        continue
                    seen.add(values)
                    expected="true" if oracle(*values) else "false"
                    call=f"{fn}({','.join(map(str,values))})"
                    src.append(f"#[test]\nfn test_{fn}_{i}(){{assert!({call}=={expected});}}")
            check("smallest","ab","let v=if a<b {a} else {b}; v<=a && v<=b",lambda a,b:True)
            check("largest","ab","let v=if a>b {a} else {b}; v>=a && v>=b",lambda a,b:True)
            check("tied","ab","let (x,y)=if a<b {(a,b)} else {(b,a)}; x==y",lambda a,b:a==b)
            check("weak","ab","let (x,y)=if a<b {(a,b)} else {(b,a)}; x<=y",lambda a,b:True)
            check("notstrict","ab","let (x,y)=if a<b {(a,b)} else {(b,a)}; x<y",lambda a,b:a!=b)
            check("independent","abc","let (x,y)=if a<b {(a,b)} else {(c,a)}; x<=y",lambda a,b,c:a<b or c<=a)
            check("other","abc","let v=if a<b {a} else {b}; v<=c",lambda a,b,c:min(a,b)<=c)
            check("nested","abc","let p=if a<b {a} else {b};let q=if p<c {p} else {c};q<=a && q<=b && q<=c",lambda *_:True)
            check("nested_bad","abc","let p=if a<b {a} else {b};let q=if p<c {c} else {p};q<=a && q<=b",lambda a,b,c:c<=min(a,b))
            check("both","abc","if a>=b || a>=c {return false;} let x=if b<c {b} else {c}; x!=a",lambda a,b,c:a<min(b,c))
            check("clamp","abc","if a>b {return false;} let v=if c<a {a} else if c>b {b} else {c}; a<=v && v<=b",lambda a,b,c:a<=b)
            check("partial","abc","let v=if a<b {a} else if c>b {b} else {c}; v<=a",lambda a,b,c:a<b or min(c,b)<=a)
    src.append("""#[inline(never)]
fn charges(rows:Span<(u64,u64,u64)>)->u128{
    let mut total:u128=0;
    for row in rows {
        let (quote,cap,limit)=*row;
        let interim=if quote<cap {quote} else {cap};
        let billed=if interim<limit {interim} else {limit};
        if billed>cap || billed>limit || billed>quote {panic_with_felt252('overcharge');}
        total+=billed.into();
    };
    total
}
#[inline(never)]
fn gate(a:u64,b:u64,c:u64)->u64{
    let rate=if a<b {a} else if c>b {c} else {b};
    if rate>a {panic_with_felt252('rate');}
    rate
}
#[test]
#[should_panic(expected: ('rate',))]
fn third(){gate(4,4,9);}
#[inline(never)]
fn log(a:u64,b:u64)->(u64,Array<u64>){
    let mut events=array![];
    let value=if a<b {events.append(1);a} else {events.append(2);b};
    if value>a {panic_with_felt252('over');}
    (value,events)
}
#[test]
fn record(){assert!(log(1,2)==(1,array![1]));assert!(log(3,2)==(2,array![2]));}
#[inline(never)]
fn live(a:u64,b:u64)->u64{
    let (x,y)=if a<b {(a,b)} else {(b,a)};
    y-x
}
#[test]
fn distance(){assert!(live(1,2)==1);assert!(live(7,2)==5);assert!(live(9,9)==0);}
""")
    for n in (0,1,2,8,32,96,256):
        rows=[((i*29)%137,(i*43)%151,i%73) for i in range(n)]
        total=sum(min(r) for r in rows)
        src.append(f"#[test]\nfn invoice_{n}(){{assert!(charges(array!{rows}.span())=={total});}}")
    return "\n".join(src)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
