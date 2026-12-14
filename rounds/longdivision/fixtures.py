"""Public quotient, remainder, monetary conversions and mixed fallbacks."""
from pathlib import Path
import sys
from runtime import B,MAX,cases,program,values

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    src=[program()]
    for name,d in cases():
        src.append(f"""#[inline(never)]
fn floor_{name}(x:u256)->u256{{x/{d}}}
#[inline(never)]
fn rest_{name}(x:u256)->u256{{x%{d}}}""")
        for i,x in enumerate(list(values(d))[:15]):
            q,r=divmod(x,d)
            src.append(f"""#[test]
fn pair_{name}_{i}(){{
    let (q,r)={name}({x%B},{x//B});
    assert(q=={q},'result');
    assert(r=={r},'result');
}}
#[test]
fn only_{name}_{i}(){{
    assert(floor_{name}({x})=={q},'result');
    assert(rest_{name}({x})=={r},'result');
}}""")
    src.append("""
#[inline(never)]
fn accounts(rows:Span<u256>)->(u256,u256){
    let mut converted=0_u256;
    let mut dust=0_u256;
    for balance in rows {
        let (coins,left)=DivRem::div_rem(*balance,1000000000000000000_u256.try_into().unwrap());
        converted+=coins;
        dust+=left;
    };
    (converted,dust)
}
#[inline(never)]
fn decompose(rows:Span<u256>)->u256{
    let mut folded=0_u256;
    for packed in rows {
        let hi=*packed/0x100000000000000000000000000000000;
        let lo=*packed%0x100000000000000000000000000000000;
        folded+=lo+hi;
    };
    folded
}
#[inline(never)]
fn tagged(x:u256,d:u256)->u256{
    assert(x!=0,'earlier');
    x/d
}
#[test]
#[should_panic(expected: ('earlier',))]
fn earlier(){let _=tagged(0,0);}
#[test]
#[should_panic]
fn invalid(){let _=tagged(1,0);}
""")
    for n in (0,1,4,16,64,256):
        inputs=[(i*2**249+3636464556*i**3+17+i%3)%2**256 for i in range(n)]
        pairs=[divmod(x,10**18) for x in inputs]
        want=sum(a for a,_ in pairs),sum(b for _,b in pairs)
        packed=sum(x%B+x//B for x in inputs)
        src.append(f"""#[test]
fn cash_{n}(){{assert(accounts(array!{inputs}.span())=={want},'result');}}
#[test]
fn decode_{n}(){{assert(decompose(array!{inputs}.span())=={packed},'result');}}""")
    return "\n".join(src)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
