"""Reference arithmetic and reproducible source generation for signed regions."""
from random import Random

KINDS=("twins","distinct","join","observe","restore","spread","unit","result")


def draw(r,h):
    return r.choice((-h,-h+1,-2,-1,0,1,2,h-1,h-2,r.randrange(-h,h)))


def case(i,r):
    kind=KINDS[i%8]
    k=r.choice((16,32,64,128,128))
    t=f"i{k}"
    w=r.choice([n for n in (8,16,32,64) if n<=k//2])
    h=1<<(k-1)
    m=1<<(w-1)
    a,b,c,d=(draw(r,m) for _ in range(4))
    x,y=draw(r,h),draw(r,h)
    flag=bool(r.getrandbits(1))
    op,other,final=(r.choice(("+","-")) for _ in range(3))
    args=[]
    values=[]
    code=[]
    error=None

    def arg(name,width,val):
        args.append(f"{name}:i{width}")
        values.append(str(val))
        if width!=k:
            code.append(f"let {name}:{t}={name}.into();")

    def calc(u,s,v,wrap=False):
        nonlocal error
        z=u+v if s=="+" else u-v
        over=not -h<=z<h
        if wrap:
            return (z+h)%(2*h)-h,over
        if over and error is None:
            error=f"{t}_{'add' if s=='+' else 'sub'} "+("Overflow" if z>=h else "Underflow")
        return z

    result=t
    if kind in ("twins","distinct","join","observe"):
        independent=kind=="distinct"
        if independent and r.getrandbits(1):
            y=x
        arg("x",k,x)
        if independent:
            arg("y",k,y)
        else:
            y=x
        arg("a",w,a)
        arg("b",w,b)
        if kind in ("join","observe"):
            args.append("p:bool")
            values.append(str(flag).lower())
        code.append(f"let u=x{op}a;")
        u=calc(x,op,a)
        if kind=="observe":
            code.append("if p && u>=0 {panic_with_felt252('observed');}")
            if flag and u>=0 and error is None:
                error="observed"
        expr=f"{'y' if independent else 'x'}{other}b"
        if kind=="join":
            expr=f"if p {{{expr}}} else {{b}}"
        v=b if kind=="join" and not flag else calc(y,other,b)
        z=calc(u,final,v)
        code.append(f"let v={expr};(u,v,u{final}v)")
        expected=f"({u},{v},{z})"
        result=f"({t},{t},{t})"
    elif kind in ("restore","spread"):
        for name,value in zip("abcd",(a,b,c,d)):
            arg(name,w,value)
        if kind=="restore":
            again=r.choice(("c*d","d*c","c*a","a*d"))
            correction={"c*d":c*d,"d*c":d*c,"c*a":a*c,"a*d":a*d}[again]
            code.append(f"let u=a*b{op}c*d;u{final}{again}")
            expected=calc(calc(a*b,op,c*d),final,correction)
        else:
            arg("x",k,x)
            code.append(f"let u=x{op}a*b;let v=x{other}c*d;u{final}v")
            expected=calc(calc(x,op,a*b),final,calc(x,other,c*d))
    else:
        if kind=="unit":
            narrow=bool(r.getrandbits(1))
            if narrow:
                x=a
            arg("x",w if narrow else k,x)
            distance=h-m if narrow else 0
            offset=(distance+r.choice((1,1,1,2)))*r.choice((-1,1))
            method="add" if op=="+" else "sub"
            code.append(f"x.overflowing_{method}({offset})")
            z,over=calc(x,op,offset,True)
            expected=f"({z},{str(over).lower()})"
            result=f"({t},bool)"
        else:
            if r.randrange(3)==0:
                a=b=c=d=-m
            for name,value in zip("abcd",(a,b,c,d)):
                arg(name,w,value)
            arg("x",k,x)
            code.append(f"let (u,flag)=(a*b).overflowing_add(c*d);(u,flag,u{final}x)")
            u,over=calc(a*b,"+",c*d,True)
            z=calc(u,final,x)
            expected=f"({u},{str(over).lower()},{z})"
            result=f"({t},bool,{t})"

    invoke=f"f{i}({','.join(values)})"
    test=f"assert!({invoke}=={expected});" if error is None else invoke+";"
    attr="" if error is None else f"#[should_panic(expected: ('{error}',))]\n"
    return (f"#[inline(never)]\nfn f{i}({','.join(args)})->{result} {{ {''.join(code)} }}\n"
            f"#[test]\n{attr}fn case_{i}() {{ {test} }}")


def source(seed):
    r=Random(seed)
    return "use core::num::traits::{OverflowingAdd,OverflowingSub};\n"+"\n\n".join(case(i,r) for i in range(64))
