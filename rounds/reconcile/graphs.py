"""Branch cases. Interpret only the selected branch, then the caller."""
from random import Random

KINDS=("parts","rollback","exchange","different","reuse","guard","nested","shared")


def case(i,r):
    kind=KINDS[i%8]
    width=r.choice((8,16,32,64,128))
    signed=bool(r.randrange(2))
    t=("i" if signed else "u")+str(width)
    lo=-(2**(width-1)) if signed else 0
    hi=lo+2**width-1
    xs=[r.choice([lo,hi,0,1,r.randint(lo,hi),r.randrange(65)]) for _ in range(5)]
    if i%4!=1 and r.randrange(3)==0:
        xs=[r.randint(48,96)]+[r.randrange(36) for _ in range(4)]
    if r.randrange(4)==0:
        xs[2]=xs[1]
    flag=bool(r.randrange(2))
    left=r.randint(1,4)
    right=r.randint(1,4)
    first=0
    other=3 if kind in ("exchange","different") else 0
    remap=r.randrange(2)
    fault=None
    def check(n,op):
        nonlocal fault
        if fault is None and not lo<=n<=hi:
            side="Underflow" if signed and n<lo else "Overflow"
            fault=f"{t}_{op} {side}"
        return n
    def branch(a,x,bad,active):
        extra=(x%4)+1
        b=x if not bad else extra
        swap=bool(r.randrange(2)) and kind!="rollback"
        if kind=="rollback":
            p=f"x{a}+x{x}"
            n=check(xs[a]+xs[x],"add") if active else 0
        elif kind=="shared":
            p=f"x{a}-x{x}-x{x}"
            n=check(check(xs[a]-xs[x],"sub")-xs[x],"sub") if active else 0
        else:
            p=f"x{a}-x{x}"
            n=check(xs[a]-xs[x],"sub") if active else 0
        expr=[p,f"x{b}",f"x{a}"]
        val=[n,xs[b],xs[a]]
        if swap:
            expr[0],expr[1]=expr[1],expr[0]
            val[0],val[1]=val[1],val[0]
        if kind=="shared":
            expr[2]=f"x{x}"
            val[2]=xs[x]
        return "("+",".join(expr)+")",val
    p,l=branch(first,left,False,flag)
    alt=kind=="nested" and xs[4]<xs[2]
    q,k=branch(other,right,kind in ("different","reuse"),not flag and not alt)
    arms=f"if f {{{p}}} else {{{q}}}"
    if kind=="nested":
        u,j=branch(0,4,False,not flag and alt)
        arms=f"if f {{{p}}} else if x4<x2 {{{u}}} else {{{q}}}"
        if alt:
            k=j
    a,b,z=l if flag else k
    body="".join(f"let _=x{j};" for j in range(5))
    body+=f"let (a,b,z)={arms};"
    if kind=="guard":
        body+="assert(a!=0,'paused');"
        if a==0 and fault is None:
            fault="paused"
    if kind=="rollback":
        expr="a-b"
        want=check(a-b,"sub")
    else:
        expr="a+b" if remap else "b+a"
        want=check(a+b,"add")
        if kind=="shared":
            expr+="+z"
            want=check(want+z,"add")
    # Return the intermediate cell and the selected total as well.
    body+=f"({expr},a,z)"
    params=",".join(f"x{j}:{t}" for j in range(5))
    call=f"apply_{i}({','.join(map(str,xs))},{str(flag).lower()})"
    expect=f"#[should_panic(expected: ('{fault}',))]\n" if fault else ""
    test=f"let _={call};" if fault else f"assert!({call}=={(want,a,z)});"
    return f"#[inline(never)]\nfn apply_{i}({params},f:bool)->({t},{t},{t}){{{body}}}\n#[test]\n{expect}fn case_{i}(){{{test}}}"


def source(seed):
    rng=Random(seed)
    return "\n\n".join(case(i,rng) for i in range(64))+"\n"
