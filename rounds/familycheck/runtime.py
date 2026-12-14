"""Give the VM runtime data, independently of the compiler and its literal folding."""
from pathlib import Path
from collections import Counter
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "loopfamily"))
from fixtures import examples

sys.path.insert(0, str(HERE.parent / "batchcheck"))
from run import Compilation, capture, live, load, store, verify

LEFT = ("rangecursor", "7c6cc792ad8e6376cd7b2fd8fdb0d2e966dc99dc")
RIGHT = ("loopfamily", "7f05bb25bf5b3e0b004217c3f461c900ab2da9cd")
SRC = (HERE.parent / "loopfamily/inputs.cairo").read_text()


def tests():
    yield from examples()
    for n in (512,1024,2048,4096):
        xs = [i*7+30 for i in range(n)]
        ys = [i-2345 for i in range(n)]
        yield "bill",[xs,ys,n,n],(sum(xs),-sum(ys))
        yield "debit",[xs,n//2,n,sum(xs)*2],sum(xs[n//2:])
        yield "serial",[xs,n//2,n],xs
        yield "append",[xs,n,n],2*sum(xs)
        yield "copy",[xs,n//2,n,n],xs[n//2:]+xs
        yield "bill",[xs,ys,n,n+1],"Index out of bounds"


def jobs():
    for i,(method,args,value) in enumerate(tests()):
        if isinstance(value, str):
            result = {"panic":[int.from_bytes(value.encode(),"big")]}
        else:
            result = {"ok":list(value) if isinstance(value,tuple) else value}
        yield dict(id=f"{method}_{i}",module="bills",method=method,args=args,expect=result)


def main(mode):
    compiled=Compilation(LEFT,RIGHT,{"bills":SRC}, HERE/"programs.json.gz")
    if mode=="capture":
        compiled.build()
    data=compiled.read()
    plans=list(jobs())
    path=HERE/"observations.json.gz"
    if mode in ("capture","live"):
        result=live(data,plans,capture.WORK/LEFT[0])
        if path.exists():
            if load(path)["runs"]!=result["runs"]:
                raise ValueError("VM drift")
        else:
            store(path,result)
    rows=list(verify(data,plans,load(path)))
    print("typed",len(rows),"panics",sum("panic" in x for _,x,_,_ in rows))
    print("module words",*[len(data["programs"][k]["bills"]["words"]) for k in "AB"])
    for key in ("steps","range_check","gas","holes"):
        ds=[b[key]-a[key] for _,_,a,b in rows]
        print(key,Counter((d>0)-(d<0) for d in ds),min(ds),max(ds))
    for j,_,a,b in rows:
        if int(j["id"].split("_")[-1]) in (214,226,227,249,250):
            print(j["id"],a,b)


if __name__=="__main__":
    main(sys.argv[1] if len(sys.argv)>1 else "check")
