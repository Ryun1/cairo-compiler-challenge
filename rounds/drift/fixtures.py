"""Signed subtotals. Host-side checks stop at the first exceptional instruction."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    chunks=[]
    def test(name,call,result,error=None):
        chunks.append("#[test]")
        if error:
            chunks.append(f"#[should_panic(expected: ('{error}',))]")
            body=f"{call};"
        else:
            body=f"assert!({call}=={result});"
        chunks.append(f"fn {name}() {{ {body} }}")

    for k in (16,32,64,128):
        t=f"i{k}"
        s=f"u{k//2}"
        m=(1<<(k//2))-1
        lo=-(1<<(k-1))
        hi=-lo-1
        for n in (2,3,4,8,16,32):
            for add in (True,False):
                op="+" if add else "-"
                name=("credit" if add else "debit")+f"_{t}_{n}"
                args=",".join(f"a{i}:{s}" for i in range(n))
                casts="".join(f"let x{i}:{t}=a{i}.into();" for i in range(n))
                expr="base"+"".join(f"{op}x{i}" for i in range(n))
                chunks.append(f"#[inline(never)]\nfn {name}(base:{t},{args})->{t} {{{casts}{expr}}}")
                limit=hi if add else lo
                direction=1 if add else -1
                for j,(base,row) in enumerate((
                    (0,[0]*n),(0,[m]*n),(-45,list(range(n))),
                    (limit-direction*n,[1]*n),(limit,[1]*n),
                    (limit-direction*(n-1),[1]*n),(limit,[0]*(n-1)+[m]),
                    (limit-direction*m,[m]+[0]*(n-2)+[1]),
                    (lo if add else hi,[m]*n))):
                    result=base+direction*sum(row)
                    error=None if lo<=result<=hi else f"{t}_"+("add Overflow" if add else "sub Underflow")
                    values=','.join(map(str,row))
                    test(f"t_{name}_{j}",f"{name}({base},{values})",result,error)

        for key,body,rhs in [
            ("other","b+a-c",lambda b,a,c:b+a-c),
            ("neg","b+a+c",lambda b,a,c:b+a+c),
            ("repeat","let _=c; (b+a)+(b+a)",lambda b,a,c:2*(b+a)),
            ("live","let u=b+a; (u,u+c)",lambda b,a,c:(b+a,b+a+c)),
            ("break","let u=b+a; if u==0 {panic_with_felt252('pause');} u+c",lambda b,a,c:b+a+c),
            ("commute","c+(a+b)",lambda b,a,c:b+a+c),
            ("shared","let u=b+a; u+(c+c)",lambda b,a,c:b+a+2*c),
        ]:
            fn=f"{key}_{t}"
            narrow=f"i{k//2}" if key=="neg" else s
            ret=f"({t},{t})" if key=="live" else t
            chunks.append(f"""#[inline(never)]
fn {fn}(b:{t},x:{narrow},y:{narrow})->{ret} {{
    let a:{t}=x.into(); let c:{t}=y.into(); {body}
}}""")
            for j,(base,a,c) in enumerate(((hi,1,1),(-4,4,2),(lo,0,3),(hi-2,2,2),(23,8,7))):
                if key=="neg" and j==0:
                    c=-1
                ans=rhs(base,a,c)
                value=ans[-1] if key=="live" else ans
                err=None
                if base+a>hi:
                    err=f"{t}_add Overflow"
                elif key=="break" and base+a==0:
                    err="pause"
                elif value>hi or value<lo:
                    err=f"{t}_"+("sub" if key=="other" else "add")+(" Overflow" if value>hi else " Underflow")
                test(f"t_{fn}_{j}",f"{fn}({base},{a},{c})",ans,err)
    chunks.append("""#[inline(never)]
fn invoices(mut balance:i128, mut rows:Span<(u64,u64,u64,u64,u64,u64,u64,u64)>)->i128 {
    while let Some(row)=rows.pop_front() {
        let (a,b,c,d,e,f,g,h)=*row;
        balance=debit_i128_8(balance,a,b,c,d,e,f,g,h);
    };
    balance
}""")
    for n in (0,1,2,8,32,96,256):
        rows=[tuple(i*7+j for j in range(8)) for i in range(n)]
        test(f"invoices_{n}",f"invoices(-153,array!{rows}.span())",-153-sum(map(sum,rows)))
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
