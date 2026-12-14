"""Checked net values, repeated charges and separate observable exits."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench

M=2**128-1
DEBIT="u128_sub Overflow"
CREDIT="u128_add Overflow"
COUNTS=(2,3,4,5,6,8,9,10,12,16,24,32)


def methods():
    for n in COUNTS:
        for prefix, width, sign in (("fees",n,"-"),("rate",1,"-"),
                                    ("plan",3,"-"),("deposit",3,"+")):
            args = ["opening"]+[f"v{j}" for j in range(width)]
            spec = ", ".join(f"{v}:u128" for v in args)
            expr = "opening"+"".join(sign+args[1+j%width] for j in range(n))
            name = f"{prefix}_{n}"
            yield name,f"pub fn {name}({spec})->u128 {{ {expr} }}",sign,n,width
    for n in (5,8,9,16,32,64,121,122,123):
        name=f"double_{n}"
        lets="\n".join(f"let v{j+1}=v{j}+v{j};" for j in range(n))
        yield name,f"pub fn {name}(v0:u128)->u128 {{ {lets} v{n} }}","*",n,1


def vectors():
    for name, _, sign, n, width in methods():
        if sign == "*":
            for k, val in enumerate((0,1,M>>n,(M>>n)+1,M)):
                v=val
                for _ in range(n):
                    v+=v
                    if v>M:
                        v=CREDIT
                        break
                yield name,[val],v
            continue
        values = list(range(7,7+width))
        charges = [values[j%width] for j in range(n)]
        bound = M if sign=="+" else 0
        threshold = M-sum(charges) if sign=="+" else sum(charges)
        for start, xs in (
            (M//2,values),(threshold,values),(threshold+(1 if sign=="+" else -1),values),
            (bound,[M]*width),(bound,[0]*width),(M-bound,[0]*width),
            (M-bound,[M]+[0]*(width-1)),
        ):
            v=start
            for j in range(n):
                v+=xs[j%width] * (1 if sign=="+" else -1)
                if not 0<=v<=M:
                    v=CREDIT if sign=="+" else DEBIT
                    break
            yield name,[start,*xs],v
    # Controls which would incorrectly succeed, fail or return a
    # different error under a reassociation of the entire expression.
    for start, x, y in ((0,1,2),(100,1,2),(M,2,1),(M,1,0),(100,0,0),(M,M,M)):
        yield "right",[start,x,y],DEBIT if x<y or start<x-y else start-(x-y)
        v=start-5*x
        yield "middle",[start,x,y],(DEBIT if v<0 else "checkpoint" if y==0 else
                                     DEBIT if v<5*y else v-5*y)
        yield "observe",[start,x,y],DEBIT if v<5*y else v
        yield "restore",[start,x,y],(DEBIT if v<0 else CREDIT if v+y>M else
                                      DEBIT if v+y<5*x else v+y-5*x)


def program():
    return "\n".join(["#[inline(never)]\n"+s for _,s,*_ in methods()])+"""
#[inline(never)]
pub fn right(start:u128, x:u128, y:u128)->u128 { start-(x-y) }
#[inline(never)]
pub fn middle(start:u128, x:u128, y:u128)->u128 {
    let v=start-x-x-x-x-x;
    assert(y!=0,'checkpoint');
    v-y-y-y-y-y
}
#[inline(never)]
pub fn observe(start:u128, x:u128, y:u128)->u128 {
    let v=start-x-x-x-x-x;
    let _rest=v-y-y-y-y-y;
    v
}
#[inline(never)]
pub fn restore(start:u128, x:u128, y:u128)->u128 { start-x-x-x-x-x+y-x-x-x-x-x }
"""


def source():
    cases = [program()]
    for i,(name,args,want) in enumerate(vectors()):
        call=f"{name}({','.join(map(str,args))})"
        panic=isinstance(want,str)
        marker=f"#[should_panic(expected: ('{want}',))]\n" if panic else ""
        check=f"let _={call};" if panic else f"assert!({call}=={want});"
        cases.append(f"#[test]\n{marker}fn test_{name}_{i}(){{ {check} }}")
    return "\n".join(cases)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
