"""Independent integer oracle for cross-pass interactions."""
from random import Random

KINDS=("schedule","sibling","array","strict","equal","decode","correction","effects")


def case(i,r):
    kind=KINDS[i%len(KINDS)]
    width=r.choice((16,32,64,128))
    sign=r.choice("iu")
    t=sign+str(width)
    lo=-(1<<(width-1)) if sign=="i" else 0
    hi=lo+(1<<width)-1
    def number():
        return r.choice((lo,lo+1,lo+255,0,1,hi-1,hi,hi-255,r.randint(lo,hi)))
    a,b,c=(number() for _ in range(3))
    for _ in range(r.randrange(3)):
        if r.randrange(2):
            b=a
        else:
            c=b
    flag=bool(r.randrange(2))
    extra=""
    err=None
    result=t
    if kind in ("schedule","sibling","strict","equal","effects"):
        first,second,third=r.choice(("abc","acb","bac","bca","cab","cba"))
        x,y,z=[dict(a=a,b=b,c=c)[j] for j in (first,second,third)]
        params=f"a:{t},b:{t},c:{t}"
        args=f"{a},{b},{c}"
        if kind=="schedule":
            body="if x>y {return x;} if y>z {return y;} if z<x {panic_with_felt252('schedule');} z"
            value=x if x>y else y if y>z else z
        elif kind=="sibling":
            params+=",flag:bool"
            args+=","+str(flag).lower()
            body="let w=if flag {if x<y {x} else {y}} else {z}; if w>y {z} else if x>z {w} else {y}"
            w=min(x,y) if flag else z
            value=z if w>y else w if x>z else y
        elif kind=="strict":
            body="if x>=y {return y;} if y>z {return z;} if x==z {panic_with_felt252('tie');} x"
            value=y if x>=y else z if y>z else x
        elif kind=="equal":
            body="if x<y {return z;} if x>y {return x;} if x==y {y} else {panic_with_felt252('equal')}"
            value=z if x<y else x if x>y else y
        else:
            result=f"({t},{t},u8)"
            body="let p=if x<y {1_u8} else {2_u8}; let q=if y<=z {3_u8} else {4_u8}; if z<x {return (z,y,p+q);} if z==x {panic_with_felt252('boundary');} (x,z,p*q)"
            p=1 if x<y else 2
            q=3 if y<=z else 4
            if z==x: err="boundary"
            value=(z,y,p+q) if z<x else (x,z,p*q)
        body=f"let (x,y,z)=({first},{second},{third});"+body
    elif kind=="array":
        params=f"a:{t},b:{t},c:{t}"
        args=f"{a},{b},{c}"
        keys=[r.choice("abc") for _ in range(r.randint(1,6))]
        values=[dict(a=a,b=b,c=c)[k] for k in keys]
        body=f"let _=(a,b,c);let mut q=array![{','.join(keys)}].span();"
        for j in range(r.randint(1,4)):
            back=r.randrange(2)
            op="back" if back else "front"
            body+=f"let u{j}=*q.pop_{op}().expect('end{j}');"
            if not values:
                if not err: err=f"end{j}"
                z=0
            else:
                z=values.pop(-1 if back else 0)
            if j:
                body+=f"let _=u{j-1};"
        body+=f"u{j}"
        value=z
    elif kind=="decode":
        n=r.choice((0,1,255,256,65535,65536,hi,hi+1))
        params=f"base:{t},wire:felt252"
        args=f"{a},{n}"
        body=f"let mut q=array![wire,wire].span();let x:u8=(*q.pop_front().unwrap()).try_into().expect('wire');let y:u8=(*q.pop_back().unwrap()).try_into().expect('wire');let u:{t}=x.into();let v:{t}=y.into();base+u-v"
        if n>255: err="wire"
        elif a+n>hi: err=f"{t}_add Overflow"
        value=a
    else:
        t=f"i{width}"
        result=t
        h=1<<(width-1)
        a=r.choice((-h,-h+1,h-1,h-128,h-129,h-256,0,r.randint(-h,h-1)))
        d=r.choice((-128,-127,-1,0,1,127,r.randint(-128,127)))
        k=r.choice((127,128,129))
        op=r.choice("+-")
        v=a
        for term in (k,d,k):
            v=v+term if op=="+" else v-term
            if err is None and not -h<=v<h:
                err=t+("_add " if op=="+" else "_sub ")+("Overflow" if v>=h else "Underflow")
        params=f"x:{t},fee:i8"
        args=f"{a},{d}"
        body=f"let y:{t}=fee.into();x{op}{k}{op}y{op}{k}"
        value=v
    marker=f"#[should_panic(expected: ('{err}',))]\n" if err else ""
    expr=f"check_{i}({args})"
    check=f"{expr};" if err else f"assert!({expr}=={value});"
    return f"#[inline(never)]\nfn check_{i}({params})->{result} {{{body}}}\n#[test]\n{marker}fn case_{i}() {{{check}}}"


def source(seed):
    r=Random(seed)
    return "\n\n".join(case(i,r) for i in range(64))+"\n"
