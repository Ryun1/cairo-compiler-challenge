"""Compare all output limbs including the remainder, on the same interpreter."""
from collections import Counter
from pathlib import Path
from random import Random
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"batchcheck"))
from run import Compilation, capture, live, load, store, verify

LEFT=("equinox","c8dca1b63e233152403504109340fd9989e9f4c2")
RIGHT=("longdivision","5c22f484860769ecc0d26e4e71c5f4407683e822")
B=1<<128
MAX=B*B-1
DIVS=(1,2,3,10,16,36,10000,10**18,1<<64,(1<<64)+1,10**27,1<<96,(1<<122)-1,
      1<<122,(1<<122)+1,B-1,B,2*B,3*B,(1<<64)*B,(B-1)*B,B+1,MAX)


def cases():
    for i,d in enumerate(DIVS):
        yield f"scale_{i}",d


def program():
    return """use core::num::traits::DivRem;
"""+"\n".join(f"""#[inline(never)]
pub fn {name}(lo:u128, hi:u128)->(u256,u256){{
    let x = u256 {{low:lo,high:hi}};
    DivRem::div_rem(x, {d}_u256.try_into().unwrap())
}}""" for name,d in cases())+"""
#[inline(never)]
pub fn varying(lo:u128, hi:u128, d:u256)->(u256,u256){
    let x=u256{low:lo,high:hi};
    DivRem::div_rem(x,d.try_into().unwrap())
}
"""


def limbs(x):
    return [x%B,x//B]


def values(d):
    yield from (0,1,B-1,B,B+1,MAX,MAX-1,d-1,d,min(MAX,d+1))
    for h in (0,1,min(d-1,B-1),min(d,B-1),B-1):
        for lo in (0,1,B-1):
            yield h*B+lo
    rng=Random(228319+d)
    for k in range(135):
        if k%3==0:
            yield rng.randrange(MAX+1)
        else:
            q=rng.randrange(MAX//d+1)
            yield max(0,min(MAX,q*d+rng.choice((-1,0,1,d-1))))


def jobs():
    for name,d in cases():
        for i,x in enumerate(values(d)):
            q,r=divmod(x,d)
            for fn in ([name,"varying"] if i<16 else [name]):
                args=limbs(x)+([limbs(d)] if fn=="varying" else [])
                yield dict(id=f"{name}_{i}_{fn}",method=fn,module="quotients",args=args,
                           expect={"ok":[limbs(q),limbs(r)]})


def main(mode="check",left=LEFT,right=RIGHT,folder=HERE):
    if not __debug__:
        raise ValueError("Enable assertions")
    compiled=Compilation(left,right,{"quotients":program()},folder/"programs.json.gz")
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
    print("typed",len(rows))
    print("module words",*[len(data["programs"][k]["quotients"]["words"]) for k in "AB"])
    assert len(rows)==len(plans)==176*len(DIVS)
    for field in ("steps","range_check","holes"):
        delta=[(b.get(field,0)-a.get(field,0),job["id"],a.get(field,0),b.get(field,0)) for job,value,a,b in rows]
        print(field,Counter((d>0)-(d<0) for d,*_ in delta),min(delta),max(delta))
    for name,d in [*cases(),("varying",0)]:
        print(name,d,Counter(tuple((x["steps"],x.get("range_check",0),x["holes"]) for x in (a,b))
                         for job,value,a,b in rows if job["method"]==name))
    return rows


if __name__=="__main__":
    main(sys.argv[1] if len(sys.argv)>1 else "check")
