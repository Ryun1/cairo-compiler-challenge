"""Give the VM runtime data, independently of the compiler and its literal folding."""
from pathlib import Path
from collections import Counter
import sys

HERE = Path(__file__).resolve().parent
from fixtures import source

sys.path.insert(0, str(HERE.parent / "batchcheck"))
from run import Compilation, capture, live, load, store, verify

LEFT = ("zenith", "077c9d25b74e223da48ee043f0045641bb8dd9e6")
RIGHT = ("rematerialize", "56f4b467c8125ef2e846150c0d0f22482a78f784")
SRC = "pub fn search" + source().split("fn search")[1].split("fn held")[0]


def jobs():
    for n in (0,1,2,3,4,5,7,8,15,16,32,64,128,256,512,1024,1536,4096):
        xs = [j*17+5 for j in range(n)]
        for i, key in enumerate((0, 5, 5+17*(n//2), 5+17*max(0,n-1))):
            for j, start in enumerate((0, 1, n//2, n, 2**32-1)):
                want = next((k for k in range(start,n) if xs[k] == key), None)
                yield dict(id=f"query_{n}_{i}_{j}", module="table", method="search",
                           args=[xs, key, start], expect={"ok":want})


def main(mode):
    compiled=Compilation(LEFT,RIGHT,{"table":SRC}, HERE/"programs.json.gz")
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
    print("module words",*[len(data["programs"][k]["table"]["words"]) for k in "AB"])
    for key in ("steps","range_check","gas","holes"):
        ds=[b[key]-a[key] for _,_,a,b in rows]
        print(key,Counter((d>0)-(d<0) for d in ds),min(ds),max(ds))
    for j,_,a,b in rows:
        if j["id"] in ("query_1536_0_0","query_4096_3_0"):
            print(j["id"],a,b)


if __name__=="__main__":
    main(sys.argv[1] if len(sys.argv)>1 else "check")
