"""Reproducible mixed-program generator and source-level integer interpreter."""
from random import Random

WIDTHS=(8,16,32,64,128)
M=(1<<256)-1
KINDS=("widen","interrupt","settle","reverse","parser","signed","carry","price")


def word(v):
    assert 0<=v<=M
    return f"u256{{low:{v%(1<<128)}, high:{v>>128}}}"


def emit(i,args,ty,body,params,value=None,error=None):
    assert (error is None)!=(value is None)
    call=f"f{i}({params})"
    check=f"assert!({call}=={value});" if error is None else call+";"
    extra="" if error is None else f"#[should_panic(expected: ('{error}',))]\n"
    return (f"#[inline(never)]\nfn f{i}({args})->{ty} {{ {body} }}\n"
            f"#[test]\n{extra}fn case_{i}() {{ {check} }}")


def draw(r,m):
    return r.choice((0,1,m,m-1,r.randrange(m+1),r.randrange(min(m+1,101))))


def widened(r,i,stop):
    n=r.choice((2,3,4,5,8,12,16,24))
    ws=[r.choice(WIDTHS) for _ in range(n+1)]
    xs=[draw(r,2**w-1) for w in ws]
    if r.getrandbits(1):
        xs=[2**ws[0]-1]+[r.randrange(10) for _ in ws[1:]]
    at=r.randint(1,n-1) if stop else 0
    target=r.choice((0,1,2**ws[0]-1,max(0,xs[0]-sum(xs[1:at+1]))))
    args=','.join(f'x{j}:u{w}' for j,w in enumerate(ws))
    body="let mut v:u256=x0.into();"
    v,err=xs[0],None
    same=r.getrandbits(1)
    if same:
        body+=''.join(f'let a{j}:u256=x{j}.into();' for j in range(1,n+1))
    for j,x in enumerate(xs[1:],1):
        charge=f'a{j}' if same else f'x{j}.into()'
        body+=f'v = v - {charge};'
        if j==at:
            body+=f"if v=={target} {{panic_with_felt252('intermediate');}}"
        if err:
            continue
        v-=x
        if v<0:
            err="u256_sub Overflow"
        elif j==at and v==target:
            err="intermediate"
    return emit(i,args,"u256",body+"v",','.join(map(str,xs)),None if err else word(v),err)


def settlement(r,i,reverse):
    w=r.choice((*WIDTHS,256,256))
    n=r.choice((0,1,2,3,7,16,25))
    xs=[draw(r,2**w-1) for _ in range(n)]
    a=r.choice((M,0,1,2**128,min(sum(xs),M),max(min(sum(xs),M)-1,0),r.randrange(M+1)))
    b=0
    order=["a -= x;","b += x;"]
    if reverse:
        order.reverse()
    stmt="*item" if w==256 else "(*item).into()"
    body=f"let mut b=0_u256; for item in xs {{ let x:u256={stmt}; {''.join(order)} }}; (a,b)"
    seq=','.join(map(word if w==256 else str,xs))
    params=f"array![{seq}].span(),{word(a)}"
    err=None
    for x in xs:
        if reverse and b+x>M:
            err="u256_add Overflow"
            break
        if a<x:
            err="u256_sub Overflow"
            break
        a-=x
        b+=x
        assert b<=M
    return emit(i,f"xs:Span<u{w}>,mut a:u256","(u256,u256)",body,params,
                None if err else f"({word(a)},{word(b)})",err)


def parser(r,i):
    w=r.choice((16,32,64))
    raw=[]
    for j in range(r.choice((0,1,2,3,7,11))):
        raw.extend((r.randrange(2**16),draw(r,2**w-1),r.choice((0,1,2))))
    if r.getrandbits(1):
        pos=r.randrange(len(raw)+1)
        raw[pos:]=r.choice(([2**16,4,1],[0,2**w],[123],[0,0],[0,2**250,3]))
    accum=r.choice((0,1,2**128-1,2**128-3,r.randrange(2**128)))
    params=f"array!{raw}.span(),{accum}"
    err=None
    for j in range(0,len(raw),3):
        if j+3>len(raw) or raw[j]>=2**16 or raw[j+1]>=2**w:
            err="invalid record"
            break
        if raw[j+2]:
            accum+=raw[j+1]
            if accum>=2**128:
                err="u128_add Overflow"
                break
    decl=f"#[derive(Copy, Drop, Serde)]\nstruct Row{i} {{code:u16,qty:u{w},paid:bool}}\n"
    body=("while !xs.is_empty() { "
          f"let p:Row{i}=Serde::deserialize(ref xs).expect('invalid record');"
          "if p.paid {total+=p.qty.into();} }; total")
    return decl+emit(i,"mut xs:Span<felt252>,mut total:u128","u128",body,params,
                     None if err else accum,err)


def arithmetic(r,i,signed):
    w=r.choice((16,32,64,128)) if signed else 256
    ty=f"i{w}" if signed else "u256"
    bound=2**(w-int(signed))
    xs=[draw(r,bound-1) for j in range(r.randrange(4,14))]
    if signed:
        xs=[x if r.getrandbits(1) else -x for x in xs]
    if r.randrange(3)==0:
        xs=[x//len(xs) for x in xs]
    v,err=xs[0],None
    expr="x0"
    for j,x in enumerate(xs[1:],1):
        sub=signed and r.getrandbits(1)
        expr+=(" - " if sub else " + ")+f"x{j}"
        if err:
            continue
        v=v-x if sub else v+x
        if v>=bound or v<(-bound if signed else 0):
            reason="Underflow" if signed and v<0 else "Overflow"
            err=f"{ty}_{'sub' if sub else 'add'} {reason}"
    literal=str if signed else word
    return emit(i,','.join(f'x{j}:{ty}' for j in range(len(xs))),ty,expr,
                ','.join(map(literal,xs)),None if err else literal(v),err)


def price(r,i):
    xs=[draw(r,2**32-1) for _ in range(r.choice((0,1,2,5,12,32)))]
    rate=draw(r,2**32-1)
    den=r.choice((0,1,3,10000,r.randrange(1,2**32)))
    stop=r.choice((0,1,17,2**32-1))
    body=f"for x in xs {{ if *x=={stop} {{break;}} let v:u64=(*x).into(); s+=v*r/d; }}; s"
    s=r.choice((0,1,2**64-1,2**64-16))
    params=f"array!{xs}.span(),{s},{rate},{den}"
    err=None
    for x in xs:
        if x==stop:
            break
        if not den:
            err="Division by 0"
            break
        s+=x*rate//den
        if s>=2**64:
            err="u64_add Overflow"
            break
    return emit(i,"xs:Span<u32>,mut s:u64,r:u64,d:u64","u64",body,params,None if err else s,err)


def source(seed):
    r=Random(seed)
    def case(i):
        k=i%8
        if k in (0,1):
            return widened(r,i,k==1)
        if k in (2,3):
            return settlement(r,i,k==3)
        if k==4:
            return parser(r,i)
        if k in (5,6):
            return arithmetic(r,i,k==5)
        return price(r,i)
    return "\n\n".join(case(i) for i in range(64))+"\n"
