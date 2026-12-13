"""MacOS process boundary. Measure one release CLI invocation in a fresh child."""
from pathlib import Path
import json
import os
import sys
import tempfile
import statistics
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
from measure import ENV,WORK,revision,host,digest


def inputs():
    yield "language",(HERE.parent/"language/workloads.cairo").read_text().split("#[test]")[0]
    for n in (16,64,256,512,1024):
        # Distinct checked prefixes are observable via the error return.
        code=["pub fn decode(mut xs:Span<felt252>)->Result<u128,u32> {","let mut cost=0_u128;"]
        for i in range(n):
            code.append(f"let Some(v)=xs.pop_front() else {{return Result::Err({2*i});}};")
            code.append(f"let Option::Some(x):Option<u32>=(*v).try_into() else {{return Result::Err({2*i+1});}};")
            code.append("let y:u128=x.into(); cost+=y;")
        code.append("Result::Ok(cost)\n}")
        yield f"decode_{n}","\n".join(code)+"\n"
    for n in (16,64,256,512,1024):
        code=["pub fn accrue(x:i128,y:i128)->i128 {"]
        for i in range(n):
            code.append(f"let x=x {'-' if i%3==0 else '+'} (y+{2*i+9});")
        code.append("x\n}")
        yield f"accrue_{n}","\n".join(code)+"\n"


def measure(tree,file,out):
    out.unlink(missing_ok=True)
    executable=tree/"target/release/cairo-compile"
    start=time.perf_counter_ns()
    pid=os.fork()
    if pid==0:
        try:
            os.chdir(tree)
            os.execve(executable,[executable,"-s",file,out],ENV)
        finally:
            os._exit(126)
    _,status,usage=os.wait4(pid,0)
    end=time.perf_counter_ns()
    if status or not out.is_file():
        raise RuntimeError(f"Compilation failed {file=} {tree.name=} {status=}")
    return dict(sha256=digest(out),size=out.stat().st_size,
                us=round((usage.ru_utime+usage.ru_stime)*1e6),
                wall=(end-start)//1000,rss_bytes=usage.ru_maxrss)


def build(folder,cycles,limit):
    if sys.platform!="darwin":
        raise RuntimeError("MacOS RSS units required")
    roots={"A":WORK/"relation","B":WORK/"domtree"}
    def pins():
        return {a:dict(**revision(t),cli=digest(t/"target/release/cairo-compile")) for a,t in roots.items()}
    meta=dict(machine=host(),revisions=pins(),script=digest(Path(__file__)),cycles=cycles,limit=limit)
    folder.mkdir(exist_ok=True)
    def save(p,value):
        with p.open("x") as f:
            json.dump(value,f,sort_keys=True,indent=2)
            f.write("\n")
    path=folder/"manifest.json"
    if not path.exists():
        save(path,meta)
    assert json.loads(path.read_text())==meta
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        src=Path(tmp)/"input.cairo"
        out=Path(tmp)/"program.sierra"
        for name,code in inputs():
            if name!="language" and int(name.split("_")[-1])>limit:
                continue
            path=folder/(name+".json")
            src.write_text(code)
            if not path.exists():
                runs=[]
                for arm in "ABBA"*cycles:
                    trial=measure(roots[arm],src,out)
                    runs.append(dict(arm=arm,**trial))
                    print(name,arm,trial["us"],trial["rss_bytes"],flush=True)
                assert pins()==meta["revisions"]
                save(path,dict(source=digest(src),samples=runs))
            row=json.loads(path.read_text())
            assert row["source"]==digest(src)
            assert len({x["sha256"] for x in row["samples"]})==1


def review(folder):
    import hashlib
    meta=json.loads((folder/"manifest.json").read_text())
    assert meta["script"]==digest(Path(__file__))
    for name,code in inputs():
        if name!="language" and int(name.split("_")[-1])>meta["limit"]:
            continue
        row=json.loads((folder/(name+".json")).read_text())
        assert row["source"]==hashlib.sha256(code.encode()).hexdigest()
        runs=row["samples"]
        assert "".join(x["arm"] for x in runs)=="ABBA"*meta["cycles"]
        assert len({(x["sha256"],x["size"]) for x in runs})==1
        def median(k,a):
            return statistics.median(x[k] for x in runs if x["arm"]==a)
        print(name,*[int(median(k,a)) for k in ("us","rss_bytes","wall") for a in "AB"])


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    if len(sys.argv)==4:
        build(Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]))
    review(Path(sys.argv[1]))
