"""Independent expected results for exact recombination after branching."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    code=[]
    for width in (8,16,32,64,128):
        for sign in ("u","i"):
            t=f"{sign}{width}"
            lo=0 if sign=="u" else -(2**(width-1))
            hi=lo+2**width-1
            def checked(op,x,y):
                value=x-y if op=="sub" else x+y
                if not lo<=value<=hi:
                    fault="Underflow" if value<lo and sign=="i" else "Overflow"
                    raise ArithmeticError(f"{t}_{op} {fault}")
                return value
            def evaluate(kind,a,b,c,f):
                sub=lambda x,y:checked("sub",x,y)
                add=lambda x,y:checked("add",x,y)
                if kind=="rollback":
                    x,y=(add(a,b),b) if f else (add(a,c),c)
                    return sub(x,y)
                if kind=="vary":
                    x,y,z=(sub(a,b),b,a) if f else (b,sub(c,b),c)
                    return (add(x,y),z)
                if kind=="partial":
                    x,y=(sub(a,b),b) if f else (c,sub(a,b))
                elif kind=="dup":
                    x,y=(sub(a,b),b) if f else (b,b)
                elif kind=="nested":
                    x,y=(sub(a,b),b) if f else ((c,sub(a,c)) if c<b else (b,sub(a,b)))
                else:
                    x,y=(sub(a,b),b) if f else (c,sub(a,c))
                if kind=="defer":
                    return add(add(x, c), y)
                return add(x,y)
            perm="let (x,y)=if f {(a-b,b)} else {(c,a-c)};"
            shapes={
                "perm":perm+"x+y",
                "rollback":"let (x,y)=if f {(a+b,b)} else {(a+c,c)};x-y",
                "vary":"let (x,y,z)=if f {(a-b,b,a)} else {(b,c-b,c)};(x+y,z)",
                "partial":"let (x,y)=if f {(a-b,b)} else {(c,a-b)};x+y",
                "dup":"let (x,y)=if f {(a-b,b)} else {(b,b)};x+y",
                "nested":"let (x,y)=if f {(a-b,b)} else if c<b {(c,a-c)} else {(b,a-b)};x+y",
                "defer":perm+"x+c+y",
            }
            cases=[(0,1,2),(lo,1,hi),(hi,0,1),(hi,hi,hi),(hi,1,0),
                    (10,5,2),(1,1,hi),(lo,lo,lo),(hi,lo,lo),(11,8,9)]
            if sign=="i":
                cases.extend([(lo,-1,1),(hi,-1,-1),(-10,-2,-4),(0,lo,hi)])
            for kind,body in shapes.items():
                name=f"{kind}_{t}"
                result=f"({t},{t})" if kind=="vary" else t
                p="c" if kind!="dup" else "_c"
                code.append(f"#[inline(never)]\nfn {name}(a:{t},b:{t},{p}:{t},f:bool)->{result}{{{body}}}")
                for i,(a,b,c) in enumerate(cases):
                    for f in (False,True):
                        call=f"{name}({a},{b},{c},{str(f).lower()})"
                        try:
                            want=evaluate(kind,a,b,c,f)
                            test=f"assert!({call}=={want});"
                            expect=""
                            label="ok"
                        except ArithmeticError as err:
                            test=f"let _={call};"
                            expect=f"#[should_panic(expected: ('{err}',))]\n"
                            label="fault"
                        code.append(f"#[test]\n{expect}fn test_{name}_{label}_{i}_{int(f)}(){{{test}}}")
    code.append("""
#[inline(never)]
fn reconcile(rows:Span<(u128,u128,u128)>) -> (u128,Array<u128>) {
    let mut sum:u128=0;
    let mut ledger=array![];
    for row in rows {
        let (total,fee,cap)=*row;
        let (net,paid)=if fee<=cap {
            ledger.append(fee);
            (total-fee,fee)
        } else {
            ledger.append(cap);
            (total-cap,cap)
        };
        sum+=net+paid;
    };
    (sum,ledger)
}
#[test]
#[should_panic(expected: ('u128_sub Overflow',))]
fn bad_post(){let _=reconcile(array![(7,3,4),(8,10,9)].span());}
#[test]
#[should_panic(expected: ('u128_add Overflow',))]
fn bad_sum(){let _=reconcile(array![(0xffffffffffffffffffffffffffffffff,3,4),(8,7,9)].span());}
""")
    for n in [0,1,8,64,256]:
        rows=[(1000+i,13*i%37,7*i%19) for i in range(n)]
        total=sum(x for x,_,_ in rows)
        paid=[min(a,b) for _,a,b in rows]
        code.append(f"#[test]\nfn ledger_{n}(){{let (sum,fees)=reconcile(array!{rows}.span());assert!(sum=={total});assert!(fees==array!{paid});}}")
    return "\n".join(code)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
