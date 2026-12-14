"""Give the VM runtime data, independently of the compiler and its literal folding."""
from pathlib import Path
from collections import Counter
import sys

HERE = Path(__file__).resolve().parent
from random import Random
from fixtures import M, DEBIT, CREDIT, methods, program, vectors

sys.path.insert(0, str(HERE.parent / "batchcheck"))
from run import Compilation, capture, live, load, store, verify

LEFT = ("zenith", "077c9d25b74e223da48ee043f0045641bb8dd9e6")
RIGHT=("balanceplan","97b23ccf0d2e194fb9db4015ea9f6df60b5d02b7")


def inputs():
    yield from vectors()
    rng=Random(344171)
    for name, _, sign, n, width in methods():
        for j in range(40):
            if sign=="*":
                x=rng.randrange(1<<(128-n)) if j%2 else rng.randrange(1<<128)
                want=x<<n
                yield name,[x],want if want<=M else CREDIT
                continue
            xs=[rng.randrange(1<<rng.choice((8,32,64,116,128))) for _ in range(width)]
            total=sum(xs[i%width] for i in range(n))
            boundary=total if sign=="-" else M-total
            if 0<=boundary<=M and j%4:
                x=max(0,min(M,boundary+rng.choice((-1,0,1))))
            else:
                x=rng.randrange(M+1)
            want=x-total if sign=="-" else x+total
            yield name,[x,*xs],DEBIT if want<0 else CREDIT if want>M else want


def jobs():
    for i,(method,args,value) in enumerate(inputs()):
        expect={"panic":[int.from_bytes(value.encode(),"big")]} if isinstance(value,str) else {"ok":value}
        yield dict(id=f"{method}_{i}", module="bank", method=method, args=args, expect=expect)


def main(mode,folder=HERE,right=RIGHT):
    if not __debug__:
        raise ValueError("Enable assertions")
    compiled=Compilation(LEFT,right,{"bank":program()},folder/"programs.json.gz")
    if mode=="capture":
        compiled.build()
    data=compiled.read()
    plans=list(jobs())
    path=folder/"observations.json.gz"
    if mode in ("capture","live"):
        result=live(data,plans,capture.WORK/LEFT[0])
        if path.exists():
            if load(path)["runs"]!=result["runs"]:
                raise ValueError("VM drift")
        else:
            store(path,result)
    rows=list(verify(data,plans,load(path)))
    print("typed",len(rows),"panics",sum("panic" in x for _,x,_,_ in rows))
    print("module words",*[len(data["programs"][k]["bank"]["words"]) for k in "AB"])
    assert len(rows)==len(plans)==2685
    for panic in (False,True):
        for field in ("steps","range_check","holes"):
            delta=[(b[field]-a[field],job["id"],a[field],b[field]) for job,value,a,b in rows
                   if ("panic" in value)==panic]
            print("panic" if panic else "ok",field,Counter((d>0)-(d<0) for d,*_ in delta),min(delta),max(delta))
    for job,value,a,b in rows:
        if job["method"] in ("fees_32","rate_32","deposit_32","plan_32","double_122") and int(job["id"].split("_")[-1])<405:
            print(job["id"],"panic" if "panic" in value else "ok",a,b)
    return rows


if __name__=="__main__":
    main(sys.argv[1] if len(sys.argv)>1 else "check")
