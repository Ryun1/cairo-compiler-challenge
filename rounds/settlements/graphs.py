"""Checked event traces generated independently of compiler analysis."""
from random import Random

KINDS=("translate","cancel","audit","late","lines","guard","scale","split")


def case(i,r):
    family=KINDS[i%len(KINDS)]
    sign=r.choice("iu")
    width=r.choice((8,16,32,64,128))
    ty=sign+str(width)
    lo=-(1<<(width-1)) if sign=="i" else 0
    hi=lo+(1<<width)-1
    def pick():
        return r.choice((lo,lo+1,hi-1,hi,0,1,2,r.randint(lo,hi)))
    err=None
    def checked(x,op,y):
        nonlocal err
        v=x+y if op=="+" else x-y
        if err is None and not lo<=v<=hi:
            err=ty+("_add " if op=="+" else "_sub ")+("Overflow" if v>hi or ty.startswith("u") else "Underflow")
        return v
    a,b,c=pick(),pick(),pick()
    if r.randrange(3)==0:
        b=a
    params=f"a:{ty}, b:{ty}, fee:{ty}"
    args=f"{a},{b},{c}"
    result=f"({ty},{ty})"
    if family in ("translate","cancel","audit","late"):
        op=r.choice("+-")
        fx,fy=f"fee{op}a",f"fee{op}b"
        if op=="+" and r.randrange(2):
            fx="a+fee"
        reverse=r.randrange(2)
        orient=">" if op=="-" else "<"
        x=checked(c,op,a)
        y=checked(c,op,b)
        first=f"let x={fx};let y={fy};"
        if family=="translate":
            if a>b:
                err=None
            body=f"if a>b {{return (a,b);}} {first} if y{orient}x {{panic_with_felt252('order');}} (x,y)"
            value=(a,b) if a>b else (x,y)
        elif family=="cancel":
            body=f"{first} if x==y && a!=b {{panic_with_felt252('equal');}} (y,x)"
            value=(y,x)
        elif family=="audit":
            result=f"Array<{ty}>"
            extra=pick()
            params+=f",floor:{ty}"
            args+=f",{extra}"
            body=f"let mut out=array![a]; {first} if y{orient}x {{out.append(floor);}} if a<b {{out.append(x);}} else {{out.append(y);}} out"
            value="array!"+str([a]+([extra] if b<a else [])+[x if a<b else y])
        else:
            a1,b1=("y","x") if reverse else ("x","y")
            body=f"{first} if a==b {{({a1},{b1})}} else {{(x,y)}}"
            value=(x,y)
    elif family in ("lines","guard"):
        n=r.choice((0,1,2,3,4,8,17))
        raw=[r.choice((-32768,32767,0,1,r.randint(-32768,32767))) for _ in range(n)]
        missing=int(bool(n) and r.randrange(6)==0)
        ops=[r.choice("+-") for _ in range(r.choice((2,3,4,6)))]
        result="(i64,Array<i16>)"
        params="xs:Span<i16>, n:u32"
        args=f"array!{raw}.span(),{n+missing}"
        total=0
        prefix="let mut s=0_i64;"
        if family=="guard":
            ty,lo,hi="i64",-(1<<63),(1<<63)-1
            total=r.choice((lo,hi,lo+1,hi-1,0,20))
            prefix="let mut s=opening;"
            params+=",opening:i64"
            args+=","+str(total)
        updates="".join(f"s{op}=v.into();" for op in ops)
        body=f"let mut i=0; {prefix} let mut audit=array![]; while i<n {{let v=*xs.at(i); audit.append(v);{updates}i+=1;}}; (s,audit)"
        for x in raw:
            for op in ops:
                total=checked(total,op,x) if family=="guard" else total+(x if op=="+" else -x)
        if missing and not err:
            err="Index out of bounds"
        value=f"({total},array!{raw})"
    elif family=="scale":
        d=r.choice((100,10000,65535,1000000))
        cap=(1<<128)-1
        x=r.choice((0,cap,cap-1,cap//2,cap//d,r.randrange(1<<128)))
        y=r.choice((0,1,d,d-1,d+1,4294967295))
        result="Option<u128>"
        params="x:u128,y:u32"
        args=f"{x},{y}"
        body=f"let a:u256=x.into();let b:u256=y.into(); ((a*b)/{d}).try_into()"
        value=f"Some({x*y//d})" if x*y//d<=cap else "None"
    else:
        cap=(1<<128)-1
        x=r.choice((0,cap,cap-1,cap//2,cap//3,r.randrange(1<<128)))
        y=r.choice((0,1,2,3,4294967295))
        z=r.choice((0,1,cap,r.randrange(1<<128)))
        params="x:u128,y:u32,z:u128"
        args=f"{x},{y},{z}"
        result="u256"
        body="let a:u256=x.into();let b:u256=y.into();let c:u256=z.into();a*b+c"
        q=x*y+z
        value=f"u256{{low:{q&cap},high:{q>>128}}}"
    marker=f"#[should_panic(expected: ('{err}',))]\n" if err else ""
    expr=f"check_{i}({args})"
    check=f"{expr};" if err else f"assert!({expr}=={value});"
    return f"#[inline(never)]\nfn check_{i}({params})->{result} {{{body}}}\n#[test]\n{marker}fn case_{i}() {{{check}}}"


def source(seed):
    r=Random(seed)
    return "\n\n".join(case(i,r) for i in range(64))+"\n"
