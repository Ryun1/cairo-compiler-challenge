from pathlib import Path
import sys
from cases import jobs,source
HERE=Path(__file__).resolve().parent
sys.path[1:1]=[str(HERE.parent/n) for n in ("userreplay","joinordercheck")]
from replay_user import Compilation,live,store,load,verify,summarize,capture

def run(kind,before,after,mode,folder=None):
    path=HERE/(folder or kind)
    inputs=source(kind)
    images=Compilation(before,after,inputs,path/"programs.json.gz")
    if mode=="capture":
        path.mkdir(exist_ok=False)
        images.build()
    data=images.read()
    out=path/"observations.json.gz"
    plans=list(jobs())
    if mode in ("capture","live"):
        result=live(data,plans,capture.WORK/before[0])
        if out.exists():
            if load(out)["runs"]!=result["runs"]:
                raise ValueError("VM drift")
        else:
            store(out,result)
    rows=list(verify(data,plans,load(out)))
    print("checked",len(rows),"panics",sum("panic" in x for _,x,_,_ in rows))
    print("assembled words",*[len(data["programs"][k]["batches"]["words"]) for k in "AB"])
    for job,value,a,b in rows:
        if job["id"].startswith(("8.","9.")):
            print(job["id"],a,b)
    for method,s in summarize(rows).items():
        print(method,s)
    return rows


if __name__=="__main__":
    run("counter",("meridian","482fea4d1d22856919776b4846aa75bc0b1a82f9"),
        ("charges","eeba8580cb17838990a788393f29deb5fb2f81d8"),
        sys.argv[1] if len(sys.argv)>1 else "check")
