"""Exercise the two actual release programs on unseen runtime callers."""
from collections import Counter
from pathlib import Path
from random import Random
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"batchcheck"))
from run import Compilation, capture, live, load, store, verify

LEFT=("equinox","c8dca1b63e233152403504109340fd9989e9f4c2")
RIGHT=("branchsum","1c764ed2f55472ef63e467ecb68a74d728ffac81")
MAX=2**128-1
OPS={
    "split": "let (x,y)=if p==0 {(a-b,b)} else {(c,a-c)};x+y",
    "reverse": "let (x,y)=if p==0 {(a+b,b)} else {(c+a,c)};x-y",
    "refund": "let (x,y)=if p==0 {(a-b,b)} else {(c,a-c)}; let z=x+y;z-c",
    "clamp": "let (x,y)=if p==0 {(a-b,b)} else if c<b {(c,a-c)} else {(b,a-b)}; y+x",
    "dup": "let (x,y)=if p==0 {(a-b,b)} else {(b,b)};x+y",
    "partial": "let (x,y)=if p==0 {(a-b,b)} else {(c,a-b)};x+y",
    "guard": "let (x,y)=if p==0 {(a-b,b)} else {(c,a-c)};assert(x!=0,'checkpoint');x+y",
    "shared": "let (x,y)=if p==0 {(a-b-b,b)} else {(a-c-c,c)};x+y+y",
    "materialize": "let (x,y,z)=if p==0 {(a-b,b,a)} else {(b,c-b,c)};let r=x+y;assert(r==z,'mismatch');r",
    "distinct": "let (x,y,z)=if p==0 {(a-b,b,a)} else {(b,c-b,a)};let r=x+y;assert(r==z,'mismatch');r",
    "wrapped": """let (x,y)=if p==0 {(a-b,b)} else {(c,a-c)};
        match core::integer::u128_overflowing_add(x,y) {Result::Ok(v)=>v,Result::Err(v)=>v}""",
    "wrong": """let (x,y)=if p==0 {(a-b,b)} else {(c,a-b)};
        match core::integer::u128_overflowing_add(x,y) {Result::Ok(v)=>v,Result::Err(v)=>v}""",
}


def program():
    return "\n".join('#[feature("corelib-internal-use")]\n#[inline(never)]\n'
        f"pub fn {name}(a:u128,b:u128,c:u128,p:u128)->u128{{let _=c;{body}}}"
        for name,body in OPS.items())


def want(name,a,b,c,p):
    def check(x):
        if x<0:
            raise ArithmeticError("u128_sub Overflow")
        if x>MAX:
            raise ArithmeticError("u128_add Overflow")
        return x
    try:
        if name=="reverse":
            fee=b if p==0 else c
            out=check(check(a+fee)-fee)
        else:
            if name=="shared":
                y=b if p==0 else c
                x=check(check(a-y)-y)
                return {"ok":check(check(x+y)+y)}
            if p==0:
                x,y=check(a-b),b
            elif name=="dup":
                x,y=b,b
            elif name in ("partial","wrong"):
                x,y=c,check(a-b)
            elif name=="clamp" and c>=b:
                x,y=b,check(a-b)
            elif name in ("materialize","distinct"):
                x,y=b,check(c-b)
            else:
                x,y=c,check(a-c)
            if name=="guard" and x==0:
                raise ArithmeticError("checkpoint")
            out=(x+y)%(MAX+1) if name in ("wrapped","wrong") else check(x+y)
            if name=="refund":
                out=check(out-c)
            if name in ("materialize","distinct") and out!=(a if p==0 or name=="distinct" else c):
                raise ArithmeticError("mismatch")
        return {"ok":out}
    except ArithmeticError as e:
        return {"panic":[int.from_bytes(str(e).encode(),"big")]}


def jobs():
    rng=Random(219118)
    cases=[(0,0,0),(0,1,0),(MAX,1,2),(MAX,MAX,MAX),(MAX,0,MAX),(MAX,MAX,0),(3,7,1),(1,0,MAX)]
    for i in range(248):
        a=rng.randrange(MAX+1)
        b,c=[rng.randrange(a+1 if i%2 else MAX+1) for _ in range(2)]
        cases.append((a,b,c))
    for name in OPS:
        for i,row in enumerate(cases):
            for p in (0,MAX):
                args=[*row,p]
                yield dict(id=f"{name}_{i}_{int(p!=0)}",module="parts",method=name,
                           args=args,expect=want(name,*args))


def main(mode="check",left=LEFT,right=RIGHT,folder=HERE):
    if not __debug__:
        raise ValueError("Enable assertions")
    compiled=Compilation(left,right,{"parts":program()},folder/"programs.json.gz")
    if mode=="capture":
        compiled.build()
    data=compiled.read()
    plans=list(jobs())
    path=folder/"observations.json.gz"
    if mode in ("capture","live"):
        result=live(data,plans,capture.WORK/left[0])
        if path.exists():
            if load(path)["runs"]!=result["runs"]:
                raise ValueError("VM drift")
        else:
            store(path,result)
    rows=list(verify(data,plans,load(path)))
    print("typed",len(rows),"panics",sum("panic" in x for _,x,_,_ in rows))
    print("module words",*[len(data["programs"][k]["parts"]["words"]) for k in "AB"])
    assert len(rows)==len(plans)==6144
    for panic in (False,True):
        for field in ("steps","range_check","holes"):
            delta=[(b[field]-a[field],job["id"],a[field],b[field]) for job,value,a,b in rows
                   if ("panic" in value)==panic]
            print("panic" if panic else "ok",field,Counter((d>0)-(d<0) for d,*_ in delta),min(delta),max(delta))
    for name in OPS:
        print(name,Counter((a["steps"],b["steps"],a["range_check"],b["range_check"])
                          for job,value,a,b in rows if job["method"]==name and "ok" in value))
    return rows


if __name__=="__main__":
    main(sys.argv[1] if len(sys.argv)>1 else "check")
