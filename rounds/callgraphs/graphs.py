"""Call-site and return-path generator with a checked mathematical integer oracle."""
from random import Random

KINDS=("exit","relay","state","wide","tail","tuple","cross","prefix")


def draw(r,w):
    n=1<<(w-1)
    return r.choice((-n,-n+1,-1,0,1,n-1,n-2,r.randrange(-n,n),r.randrange(-8,9)))


def case(i,r):
    mode=KINDS[i%len(KINDS)]
    k=r.choice((32,64,128,128))
    w=r.choice([v for v in (8,16,32,64) if v<=k//2])
    j=k if mode=="wide" else r.choice((w,k//2))
    t=f"i{k}"
    a,b,c,d=draw(r,w),draw(r,j),draw(r,w),draw(r,w)
    p,q=bool(r.getrandbits(1)),bool(r.getrandbits(1))
    bias=draw(r,w)
    trace=[]
    def op(x,s,y):
        val={"+":x+y,"-":x-y,"*":x*y}[s]
        if not trace and not -(1<<(k-1))<=val<1<<(k-1):
            name={"+":"add","-":"sub","*":"mul"}[s]
            side="Underflow" if val<0 and s!="*" else "Overflow"
            trace.append(f"{t}_{name} {side}")
        return val
    decl=f"a:i{w},b:i{j},c:i{w},d:i{w},p:bool,q:bool"
    call=f"{a},{b},{c},{d},{str(p).lower()},{str(q).lower()}"
    blob=[]
    if mode in ("tuple","cross"):
        ret="("+",".join([t]*6)+")"
        pack=mode=="tuple"
        args=f"row:({t},{t},{t},{t})" if pack else f"a:{t},b:{t},c:{t},d:{t}"
        unpack="let (a,b,c,d)=row;" if pack else ""
        plus=r.choice("+-")
        blob.append(f"""fn terms{i}({args})->{ret} {{
            {unpack}
            (a*b-c*d,a+b+c+d,b*c-a*d,b*d-c*a,a*b-c*d+c*d,a*c{plus}b*d)
        }}""")
        arg="x.into(),b.into(),c.into(),d.into()"
        if pack:
            arg=f"({arg})"
        body=f"let x=if p {{a}} else if q {{d}} else {{c}}; terms{i}({arg})"
        x=a if p else d if q else c
        ab=op(x,"*",b)
        cd=op(c,"*",d)
        diff=op(ab,"-",cd)
        expected=(diff,op(op(op(x,"+",b),"+",c),"+",d),
                  op(op(b,"*",c),"-",op(x,"*",d)),op(op(b,"*",d),"-",op(c,"*",x)),
                  op(diff,"+",cd),op(op(x,"*",c),plus,op(b,"*",d)))
    elif mode=="tail":
        k=128
        t="i128"
        ret=t
        body=f"let x:{t}=if p {{a.into()}} else {{b.into()}}; let y:{t}=if q {{c.into()}} else {{d.into()}}; x*y"
        expected=op(a if p else b,"*",c if q else d)
    else:
        state=mode=="state"
        side=f",ref history:Array<i{w}>" if state else ""
        log="history.append(a);" if state else ""
        alt="b" if j==k else "b.into()"
        blob.append(f"""#[inline(never)]
fn pick{i}(a:i{w},b:i{j},p:bool,q:bool{side})->{t} {{
    {log} if p {{return a.into();}} if q {{return {alt};}};
    {bias}
}}""")
        expr=f"pick{i}(a,b,p,q"+(",ref history" if state else "")+")"
        if mode=="relay":
            depth=r.randint(1,3)
            for hop in range(depth):
                blob.append(f"#[inline(never)]\nfn pass{i}_{hop}(a:i{w},b:i{j},p:bool,q:bool)->{t} {{ {expr} }}")
                expr=f"pass{i}_{hop}(a,b,p,q)"
        x=a if p else b if q else bias
        if mode=="prefix":
            s=r.choice("+-")
            expr=f"let x={expr};"
            body=f"{expr} let y:{t}=c.into(); let z:{t}=d.into(); let v=x*y; (v,v{s}z)"
            ret=f"({t},{t})"
            v=op(x,"*",c)
            expected=(v,op(v,s,d))
        else:
            init="let mut history=array![];" if state else ""
            extra=",*history.at(0),history.len()" if state else ""
            body=f"{init} let x={expr}; let y:{t}=c.into(); let z:{t}=d.into(); (x,x*y,x+z{extra})"
            ret=f"({t},{t},{t}"+(f",i{w},u32" if state else "")+")"
            expected=(x,op(x,"*",c),op(x,"+",d))+((a,1) if state else ())
    blob.append(f"#[inline(never)]\nfn run{i}({decl})->{ret} {{ {body} }}")
    blob.append("#[test]")
    if trace:
        blob.append(f"#[should_panic(expected: ('{trace[0]}',))]")
        test=f"run{i}({call});"
    else:
        test=f"assert!(run{i}({call})=={expected});"
    blob.append(f"fn case_{i}() {{ {test} }}")
    return "\n".join(blob)


def source(seed):
    r=Random(seed)
    return "\n\n".join(case(i,r) for i in range(64))+"\n"
