"""Generate connected expressions. A Python interpreter checks every prefix."""
from random import Random

KINDS=("dot","join","chain","shift","ledger","meter","weights","scan")
WIDTHS=(8,16,32,64)


def emit(i,args,params,ty,body,value=None,error=None):
    assert bool(error)==(value is None)
    call=f"f{i}({params})"
    code=call+";" if error else f"assert!({call}=={value});"
    panic=f"#[should_panic(expected: ('{error}',))]\n" if error else ""
    return (f"#[inline(never)]\nfn f{i}({args})->{ty} {{ {body} }}\n"
            f"#[test]\n{panic}fn case_{i}() {{ {code} }}")


def draw(r,w):
    n=1<<(w-1)
    return r.choice((-n,-n+1,-1,0,1,n-1,n-2,r.randrange(-n,n),r.randrange(-8,9)))


class Fault(Exception):
    pass


def calc(x,op,y,k):
    v={"+":x+y,"-":x-y,"*":x*y}[op]
    n=1<<(k-1)
    if not -n<=v<n:
        kind={"+":"add","-":"sub","*":"mul"}[op]
        side="Underflow" if op!="*" and v<0 else "Overflow"
        raise Fault(f"i{k}_{kind} {side}")
    return v


def program(r,i,mode):
    k=r.choice((16,32,64,128,128))
    n=r.choice((4,6,8,12))
    limit=WIDTHS.index(k//2)
    ws=[r.choice(WIDTHS[:limit+1]) for _ in range(n)]
    if mode==3 and r.randrange(2):
        ws[r.randrange(n)]=k
    args=[f"x{j}:i{w}" for j,w in enumerate(ws)]
    xs=[draw(r,w) for w in ws]
    vals=[str(v) for v in xs]
    body=[f"let a{j}:i{k}=x{j}"+(".into();" if w!=k else ";") for j,w in enumerate(ws)]
    fault=None

    def apply(x,op,y):
        nonlocal fault
        if fault is not None:
            return 0
        try:
            return calc(x,op,y,k)
        except Fault as why:
            fault=str(why)
            return 0

    if mode==1:
        for j in range(0,n,2):
            side=r.randrange(2)
            args.append(f"p{j}:bool")
            vals.append(str(bool(side)).lower())
            other=r.choice((-7,-1,0,3,127))
            body.append(f"let a{j}=if p{j} {{ a{j} }} else {{ {other} }};")
            if not side:
                xs[j]=other
    if mode in (0,1):
        total=None
        for j in range(0,n,2):
            a,b=(j,j+1) if r.randrange(4) else (j,j)
            if a==b:
                body.append(f"let _ = a{j+1};")
            term=apply(xs[a],"*",xs[b])
            op=r.choice("+-")
            expr=f"a{a}*a{b}"
            if total is None:
                total=term
            else:
                total=apply(total,op,term)
                expr=f"t {op} {expr}"
            body.append(f"let t={expr};")
    else:
        total=xs[0]
        body.append("let t=a0;")
        for j in range(1,n):
            op=r.choice("**+-" if mode==2 else "+-")
            total=apply(total,op,xs[j])
            body.append(f"let t=t {op} a{j};")
            if mode==3 and j==n//2:
                args.append("abort:bool")
                abort=not r.randrange(3)
                vals.append(str(abort).lower())
                body.append("if abort { panic_with_felt252('middle'); }")
                if abort and fault is None:
                    fault="middle"
    # Reuse inputs after the entire expression, including aliased factors.
    body.append("(t,a0)")
    return emit(i,",".join(args),",".join(vals),f"(i{k},i{k})"," ".join(body),
                None if fault else (total,xs[0]),fault)


def ledger(r,i):
    n=r.choice((2,3,4,5,8,10))
    widths=[r.choice(WIDTHS+(128,128)) for _ in range(n)]
    args=["balance:u128"]+[f"x{j}:u{w}" for j,w in enumerate(widths)]
    top=(1<<128)-1
    xs=[r.choice((0,1,(1<<w)-1,r.randrange(1<<w))) for w in widths]
    initial=r.choice((top,0,r.randrange(1<<128),min(sum(xs),top)))
    body=["let t:u256=balance.into();"]
    value=initial
    fault=None
    cutoff=r.choice((0,1,n//2,n))
    if cutoff:
        args.append("abort:bool")
        abort=not r.randrange(4)
    for j,x in enumerate(xs):
        body.append(f"let t=t - x{j}.into();")
        value-=x
        if value<0 and fault is None:
            fault="u256_sub Overflow"
        if j+1==cutoff:
            body.append("if abort {panic_with_felt252('cancelled');}")
            if abort and fault is None:
                fault="cancelled"
    body.append("t")
    params=[str(initial),*map(str,xs)]
    if cutoff:
        params.append(str(abort).lower())
    return emit(i,",".join(args),",".join(params),"u256"," ".join(body),None if fault else value,fault)


def scan(r,i,mode):
    n=r.choice((0,1,2,3,5,8,16,31))
    w=r.choice((8,16,32,64))
    if mode==6:
        k=r.choice((2*w,128))
        rows=[(draw(r,w),draw(r,w)) for _ in range(n)]
        body=f"""let mut i=0; let mut total=0_i{k};
        while i<xs.len() {{
            let (a,b)=*xs.at(i); let x:i{k}=a.into(); let y:i{k}=b.into();
            total+=x*y; i+=1;
        }}; (total,i)"""
        total=0
        error=None
        try:
            for a,b in rows:
                total=calc(total,"+",calc(a,"*",b,k),k)
        except Fault as why:
            error=str(why)
        return emit(i,f"xs:Span<(i{w},i{w})>",f"array!{rows}.span()",f"(i{k},u32)",body,
                    None if error else (total,n),error)
    top=(1<<w)-1
    xs=[r.choice((0,1,top,r.randrange(top+1))) for _ in range(n)]
    if mode==5:
        rate=r.randrange(1<<16)
        body="""let mut i=0; let mut total=0_u128;
        while i<xs.len() {
            let a:u128=(*xs.at(i)).into(); let b:u128=rate.into();
            total+=a*b+a; i+=1;
        }; total"""
        return emit(i,f"xs:Span<u{w}>,rate:u16",f"array!{xs}.span(),{rate}","u128",body,sum(xs)*(rate+1))
    cap=r.randrange(n+2)
    start=r.choice((0,1,2**128-1,2**128-4))
    body="""let mut i=0; while i<xs.len() {
        if i==cap { break; }
        let a:u128=(*xs.at(i)).into();
        total+=a; i+=1;
    }; (total,i,xs.len())"""
    value=start+sum(xs[:cap])
    error=None if value<2**128 else "u128_add Overflow"
    return emit(i,f"xs:Span<u{w}>,mut total:u128,cap:u32",f"array!{xs}.span(),{start},{cap}",
                "(u128,u32,u32)",body,None if error else (value,min(n,cap),n),error)


def source(seed):
    r=Random(seed)
    def case(i):
        mode=i%8
        if mode<4:
            return program(r,i,mode)
        if mode==4:
            return ledger(r,i)
        return scan(r,i,mode)
    return "\n\n".join(case(i) for i in range(64))+"\n"
