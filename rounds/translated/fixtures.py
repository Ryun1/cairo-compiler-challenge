"""Independent mathematical oracle for transport and cancellation at integer boundaries."""
from pathlib import Path
import sys
import operator

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


OPS={"<":operator.lt,">":operator.gt,"<=":operator.le,">=":operator.ge,
     "==":operator.eq,"!=":operator.ne}


def relation(expr,env):
    def term(s):
        return OPS[s[1:-1]](env[s[0]],env[s[-1]])
    return any(all(term(t) for t in c.split(" and ")) for c in expr.split(" or "))


def source(kinds=(False,True)):
    out=[]
    for signed in kinds:
        for n in (8,16,32,64,128):
            t=("i" if signed else "u")+str(n)
            lo=-(1<<(n-1)) if signed else 0
            hi=lo+(1<<n)-1
            points=[
                (0,0,0,0),(1,1,1,1),(2,3,5,6),(2,2,5,4),(3,2,1,4),
                (lo,hi,hi,lo),(hi,hi,lo,lo),(lo,lo,hi,hi),(hi,lo,hi,hi),
                (lo,1,hi,0),(0,1,hi,hi),(1,1,hi,lo),(lo,0,lo,0),
                (0,hi,lo,hi),(hi,0,hi,lo),(0,0,hi,lo),(1,hi,0,1),
                (2,1,0,7),(1,2,9,1),(1,1,0,2),(3,2,7,6),(2,3,3,0)]
            def calc(a,b,op):
                z=a+b if op=="+" else a-b
                return z if lo<=z<=hi else (t+("_add " if op=="+" else "_sub ")+
                    ("Underflow" if signed and z<lo else "Overflow"))

            def add(name,guard,left,right,test):
                # Use the oracle's exact arithmetic and first failure, with no
                # cancellation. The expressions are literals in this generator.
                fn=name+"_"+t
                out.append(f"""#[inline(never)]
fn {fn}(a:{t},b:{t},c:{t},d:{t})->({t},{t}){{
    let _=(a,b,c,d);
    if {guard} {{return (0,0);}}
    let x={left};
    let y={right};
    if {test} {{panic_with_felt252('ordering');}}
    (x,y)
}}""")
                def exact(expr):
                    a,op,b=expr
                    return calc(env[a],env[b],op)
                for i,values in enumerate(points):
                    env=dict(zip("abcd",values))
                    if relation(guard,env):
                        expected=(0,0)
                    else:
                        x,y=exact(left),exact(right)
                        env.update(x=x,y=y)
                        expected=(x if isinstance(x,str) else y if isinstance(y,str) else
                                  "ordering" if relation(test,env) else (x,y))
                    call=f"{fn}"+str(values)
                    out.append("#[test]")
                    if isinstance(expected,str):
                        out.append(f"#[should_panic(expected: ('{expected}',))]")
                        out.append(f"fn test_{fn}_{i}(){{{call};}}")
                    else:
                        out.append(f"fn test_{fn}_{i}(){{assert!({call}=={expected});}}")

            add("event","a>b","c+a","c+b","x>y")
            add("swapped","a>=b","a+c","c+b","x>=y")
            add("debit","a<b","c-a","c-b","x>y")
            add("credit","a>b","a-c","b-c","x>y")
            add("sum","a>b or c>d","a+c","d+b","x>y")
            add("net","a>=b or d>c","a-c","b-d","x>=y")
            add("different","a>b","c+a","d+b","x>y")
            add("different_sub","a>b","c-a","d-b","x<y")
            add("mixed","a>b","c+a","c-b","x>y")
            add("tie","a>b","c+a","c+b","x==y")
            add("reverse","a==d","c+a","b+c","x<y and b<=a")
            add("reverse_debit","a==d","c-a","c-b","x>=y and a>b")
            add("reverse_equal","a==d","a-c","b-c","x==y and b!=a")
    if True not in kinds:
        return format_program(out)
    out.append("""#[inline(never)]
fn windows(mut items:Span<(u64,u64,u64)>)->(u64,u64) {
    let mut opened = 0;
    let mut closed = 0;
    while let Some(row)=items.pop_front(){
        let (base,a,b)=*row;
        if a>b {continue;}
        let x=base+a;
        let y=base+b;
        if x>y {panic_with_felt252('range');}
        opened+=x;
        closed+=y;
    };
    (opened,closed)
}""")
    for size in (0,1,4,32,64,128,256):
        rows=[(12*i,i%7,i%13+6) for i in range(size)]
        expected=tuple(sum(r[0]+r[j] for r in rows) for j in (1,2))
        out.append(f"#[test]\nfn windows_{size}(){{assert!(windows(array!{rows}.span())=={expected});}}")
    return format_program(out)


def format_program(out):
    return ("\n".join(out)+"\n").replace(" or "," || ").replace(" and "," && ")


bench.source=source
if __name__=="__main__":
    bench.main()
