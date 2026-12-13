"""Unbounded oracle. Evaluate source updates in order and preserve the first fault."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    out=["use core::num::traits::{CheckedAdd, CheckedSub};"]
    def test(name,call,expected,panic=None):
        out.append("#[test]")
        if panic:
            out.append(f"#[should_panic(expected: ('{panic}',))]")
            body=call+";"
        else:
            body=f"assert!({call}=={expected});"
        out.append(f"fn {name}() {{ {body} }}")
    for w in (16,32,64,128):
        for sign in ("u","i"):
            t=sign+str(w)
            lo=0 if sign=="u" else -(1<<(w-1))
            hi=lo+(1<<w)-1
            for name,pattern in [
                ("credit","256 - a + 256"),("debit","-256 + a - 256"),
                ("exact","255 - a + 255"),("unsafe_left","254 - a + 256"),
                ("unsafe_right","256 - a + 254"),("negative","-256 + a - 254"),
                ("rebate","256 - a + 512 - b + 512 - c + 256"),
                ("vary","a + 256 - b + 256 + c"),
                ("both","256 - a + 256 - 256 + b - 256"),
                ("edge","a - b + c"),("reverse","-a + b - c"),
                ("many","256 - a + 256 - b + 256 - c + 256 - a + 256 - b + 256 - c + 256"),
            ]:
                fn=f"{name}_{t}"
                tokens=pattern.replace(" ","").replace("-","+-").split("+")
                terms=[(s[0]!="-",s.lstrip("-")) for s in tokens if s]
                expr="base"+"".join(("+" if add else "-")+s for add,s in terms)
                casts="".join(f"let {k}:{t}={k}0.into();" for k in "abc")
                out.append(f"#[inline(never)]\nfn {fn}(base:{t},a0:u8,b0:u8,c0:u8)->{t} {{{casts}let _=(a,b,c);{expr}}}")
                for j,(base,a,b,c) in enumerate([
                    (lo,255,255,255),(lo+255,1,2,3),(lo+256,0,255,1),(lo+257,255,255,255),
                    (hi,255,255,255),(hi-255,0,0,0),(hi-256,255,0,1),(hi-257,255,0,255),
                    (hi-511,0,1,2),(hi-512,0,1,2),(lo+511,0,1,2),(lo+512,0,1,2),
                    (12345,127,231,193),(0,1,255,7),(hi-1499,123,255,31),(lo+1024,191,255,19),
                ]):
                    value=base
                    err=None
                    for add,s in terms:
                        v=int(s) if s.isnumeric() else dict(a=a,b=b,c=c)[s]
                        value+=v if add else -v
                        if value<lo or value>hi:
                            err=t+("_add " if add else "_sub ")+("Underflow" if sign=="i" and value<lo else "Overflow")
                            break
                    test(f"t_{fn}_{j}",f"{fn}({base},{a},{b},{c})",value,err)
    out.append("""#[inline(never)]
fn debit_rows(mut quota:u128,rows:Span<(u8,u8,u8)>)->u128 {
    for row in rows {
        let (x,y,z)=*row;
        let a:u128=x.into();let b:u128=y.into();let c:u128=z.into();
        quota=quota-256+a-512+b-512+c-256;
    };
    quota
}

#[inline(never)]
fn live(x:u128,y:u8)->(u128,u128) {
    let a=x+256;
    let b:u128=y.into();
    (a,a-b+256)
}
#[inline(never)]
fn observe(x:u128,y:u8,stop:bool)->u128 {
    let a=x+256;
    if stop {panic_with_felt252('stop');}
    let b:u128=y.into();
    a-b+256
}
#[inline(never)]
fn customized(x:u64,y:u8)->u64 {
    let a=x.checked_add(256).expect('first');
    let b:u64=y.into();
    let c=a.checked_sub(b).expect('correction');
    c.checked_add(256).expect('last')
}
""")
    test("partial","live(34,255)",(290,291))
    test("stop","observe(340282366920938463463374607431768211199,1,true)",None,"stop")
    test("prior","observe(340282366920938463463374607431768211200,1,true)",None,"u128_add Overflow")
    test("late","observe(340282366920938463463374607431768211199,1,false)",None,"u128_add Overflow")
    test("normal","observe(11,1,false)",522)
    test("first","customized(18446744073709551615,1)",None,"first")
    test("last","customized(18446744073709551359,1)",None,"last")
    test("custom","customized(47,1)",558)
    for n in (0,1,2,8,32,96,256):
        rows=[((i*7)%256,(i*3)%256,255-i) for i in range(n)]
        charge=1536*n-sum(map(sum,rows))
        test(f"billing_{n}",f"debit_rows(1000000,array!{rows}.span())",1000000-charge)
    return "\n".join(out)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
