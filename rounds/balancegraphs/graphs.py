"""Evaluate source operations in observable order using independent integers."""
from random import Random

KINDS=("charges","repeat","opening","publish","reject","refund","right","shared")
M=2**128-1


def case(i,r):
    kind=KINDS[i%8]
    n=r.choice((4,5,6,8,9,10,13,16,19,24))
    width=r.randint(1,4) if kind!="repeat" else 1
    amounts=[r.choice((0,1,M,r.randrange(2**64),r.randrange(1<<128))) for _ in range(width)]
    if r.randrange(2):
        amounts=[r.randrange(2**32) for _ in range(width)]
    terms=[r.randrange(width)+1 for _ in range(n)]
    if kind=="opening":
        terms[r.randrange(n)]=0
    if kind=="shared":
        terms=[r.randrange(k+2) for k in range(n)]
    args=[0,*amounts]
    split=r.randrange(1,n)
    total=sum(args[j] for j in terms) if kind!="shared" else 0
    args[0]=r.choice((0,1,M,M//2,r.randrange(M+1),min(M,total),min(M,max(0,total-1))))
    a=args[0]
    body=[]
    failure=None
    current="x0"
    take=None
    def check(value):
        nonlocal failure
        if failure is None and not 0<=value<=M:
            failure="u128_sub Overflow" if value<0 else "u128_add Overflow"
        return value
    prior=[("x0",a),("x1",args[1])]
    for k,t in enumerate(terms):
        v=f"p{k}"
        if k==split and kind=="reject":
            body.append(f"assert({current}!=0,'empty');")
            if a==0 and failure is None:
                failure="empty"
        if k==split and kind=="publish":
            take=(current,a)
        if kind=="shared":
            other,y=prior[t]
            expr=f"{current}+{other}"
            a=check(a+y)
            prior.append((v,a))
        elif k==split and kind=="right":
            j=r.randint(1,width)
            expr=f"{current}-(x{t}-x{j})"
            a=check(a-check(args[t]-args[j]))
        elif k==split and kind=="refund":
            expr=f"{current}+x{t}"
            a=check(a+args[t])
        else:
            expr=f"{current}-x{t}"
            a=check(a-args[t])
        body.append(f"let {v}={expr};")
        current=v
    result="u128"
    if take is not None:
        result="(u128,u128)"
        current=f"({take[0]},{current})"
        a=(take[1],a)
    params=",".join(f"x{j}:u128" for j in range(len(args)))
    # Keep unused parameters valid under warning-denying test runners.
    code="".join(f"let _=x{j};" for j in range(len(args)))+"".join(body)+current
    call=f"check_{i}({','.join(map(str,args))})"
    marker=f"#[should_panic(expected: ('{failure}',))]\n" if failure else ""
    test=f"let _={call};" if failure else f"assert!({call}=={a});"
    return f"#[inline(never)]\nfn check_{i}({params})->{result}{{{code}}}\n#[test]\n{marker}fn case_{i}(){{{test}}}"


def source(seed):
    r=Random(seed)
    return "\n\n".join(case(i,r) for i in range(64))+"\n"
