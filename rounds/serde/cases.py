"""Typed result, partial-consumption and application checks for default decoders."""
from pathlib import Path
import random
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    code=[(HERE/(n+".cairo")).read_text() for n in ("invoices","actions","settlement","controls")]
    def test(name,body,panic=None):
        attr=f"#[should_panic(expected: ('{panic}',))]\n" if panic else ""
        code.append(f"#[test]\n{attr}fn {name}() {{ {body}; }}\n")
    rng=random.Random(1395)
    tail=[817,23,77]
    for n in (0,1,3,16,32,96):
        invoices=[]
        total=code_sum=0
        actions=[]
        deposits=charges=closed=0
        for i in range(n):
            identifier=rng.randrange(2**16)
            amount=rng.randrange(2**64)
            flag=rng.choice([0,0,1,2,2**250])
            invoices.extend([identifier,amount,flag])
            if flag:
                total+=amount
            code_sum+=identifier
            tag=i%4
            actions.append(tag)
            if tag==1:
                actions.append(amount)
                deposits+=amount
            elif tag==2:
                principal=rng.randrange(2**32)
                fee=rng.randrange(2**32)
                actions.extend([principal,fee])
                charges+=principal+fee
            elif tag==3:
                actions.append(identifier)
                closed+=1
        inv=f"array!{[n]+invoices+tail}.span()"
        act=f"array!{[n]+actions+tail}.span()"
        test(f"paid_{n}",f"assert!(paid({inv})==({total},{code_sum},3))")
        test(f"settle_{n}",f"assert!(settle({act})==({deposits},{charges},{closed},3))")
        for label,raw in (("invoices",inv),("actions",act)):
            test(f"{label}_{n}",f"""let mut d={raw};
                let rows={label}(ref d).expect('valid');
                assert!(rows.len()=={n});
                assert!(d==array!{tail}.span())""")
    fixtures={
        "invoices":([1,7,1],"paid","invalid invoice",
            [([],0),([9],1),([1,8],2),([2**16,5,0],1),([1,2**64,1],2),([2**250,2**250,1],1)]),
        "actions":([1,7],"settle","invalid operation",
            [([],0),([4],1),([2**250],1),([1],1),([1,2**64],2),([2],1),([2,2**32,1],2),
             ([2,1],2),([2,1,2**32],3),([3],1),([3,2**16],2)])}
    for label,(prefix,consumer,panic,bad) in fixtures.items():
        for i,(data,taken) in enumerate(bad):
            for n in (0,3,32):
                raw=[n+1]+prefix*n+data
                # Keep a real suffix on type errors. Incomplete records terminate the array.
                if any(x>=2**16 for x in data) or (label=="actions" and data==[4]):
                    raw+=tail
                remain=len(raw)-1-len(prefix)*n-taken
                suffix=f"assert!(d==array!{raw[-remain:]}.span())" if remain else "assert!(d.len()==0)"
                test(f"invalid_{label}_{i}_{n}",f"""let mut d=array!{raw}.span();
                    assert!({label}(ref d).is_none());
                    {suffix}""")
                if n==3:
                    test(f"panic_{label}_{i}",f"{consumer}(array!{raw}.span())",panic)
        for i,raw in enumerate([[],[1],[2**250]+prefix,[2**32]+prefix*2]):
            test(f"length_{label}_{i}",f"""let mut d=array!{raw}.span();
                assert!({label}(ref d).is_none());
                assert!(d.len()==0)""")
    return "\n".join(code)


if __name__=="__main__":
    bench.source=source
    bench.main()
