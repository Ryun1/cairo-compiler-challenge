"""ABBA compiler and original Starknet project boundary, with CPU, wall and RSS."""
from pathlib import Path
import json
import os
import statistics
import hashlib
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"dominance"))
import compile as cli
from measure import ENV,WORK,revision,host,digest,parse,PROJECT

PINS={"domtree":"ac11533ffa2bb8a2b53db3f7b38b631dd7c11f2b",
      "projection":"c19a91e9a11bd967f51ce2ab98855297bf63f1a9"}


def sources():
    return {n:c for n,c in cli.inputs() if n=="language" or int(n.split("_")[-1])<=256}


def application(tree,out):
    exe=tree/"target/release/cairo-test"
    start=time.perf_counter_ns()
    pid=os.fork()
    if pid==0:
        try:
            os.chdir(tree)
            with out.open("wb") as fp:
                os.dup2(fp.fileno(),1)
                os.execve(exe,[exe,"--print-resource-usage","--starknet",PROJECT],ENV)
        finally:
            os._exit(126)
    _,status,usage=os.wait4(pid,0)
    end=time.perf_counter_ns()
    if status:
        raise RuntimeError(f"Application suite failed {tree.name=} {status=}")
    counters=parse(out.read_text(),87)
    return dict(sha256=hashlib.sha256(json.dumps(counters,sort_keys=True).encode()).hexdigest(),
                size=len(counters),us=round((usage.ru_utime+usage.ru_stime)*1e6),
                wall=(end-start)//1000,rss_bytes=usage.ru_maxrss)


def run(folder,trees,cycles=5):
    if sys.platform!="darwin" or not __debug__:
        raise ValueError("Run with assertions on macOS")
    def pins():
        return {a:dict(**revision(t),cli=digest(t/"target/release/cairo-compile"),
                       binary=digest(t/"target/release/cairo-test")) for a,t in trees.items()}
    meta=dict(revisions=pins(),machine=host(),script=digest(Path(__file__)),cycles=cycles,
              driver=digest(cli.HERE/"compile.py"))
    folder.mkdir(exist_ok=True)
    def save(path,value):
        with path.open("x") as f:
            json.dump(value,f,sort_keys=True,indent=2)
            f.write("\n")
    manifest=folder/"manifest.json"
    if not manifest.exists():
        save(manifest,meta)
    assert json.loads(manifest.read_text())==meta
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        src=Path(tmp)/"input.cairo"
        out=Path(tmp)/"out.sierra"
        for name,code in {**sources(),"starknet":PROJECT}.items():
            file=folder/(name+".json")
            if not file.exists():
                src.write_text(code)
                runs=[]
                for arm in "ABBA"*cycles:
                    row=application(trees[arm],out) if name=="starknet" else cli.measure(trees[arm],src,out)
                    print(name,arm,row["us"],row["rss_bytes"],flush=True)
                    runs.append(dict(arm=arm,**row))
                assert pins()==meta["revisions"]
                save(file,dict(source=digest(src),samples=runs))
            data=json.loads(file.read_text())
            assert len({x["sha256"] for x in data["samples"]})==1


def verify(folder,commits):
    if not __debug__:
        raise ValueError("Enable assertions")
    meta=json.loads((folder/"manifest.json").read_text())
    assert meta["driver"]==digest(cli.HERE/"compile.py")
    assert meta["script"]==digest(Path(__file__)) and meta["cycles"]==5
    assert [meta["revisions"][k]["commit"] for k in "AB"]==list(commits)
    for name,code in {**sources(),"starknet":PROJECT}.items():
        data=json.loads((folder/(name+".json")).read_text())
        assert data["source"]==hashlib.sha256(code.encode()).hexdigest()
        samples=data["samples"]
        assert "".join(s["arm"] for s in samples)=="ABBA"*5
        assert len({(s["sha256"],s["size"]) for s in samples})==1
        if name!="starknet":
            original=json.loads((cli.HERE/"release"/(name+".json")).read_text())
            assert samples[0]["sha256"]==original["samples"][0]["sha256"]
        else:
            original=json.loads((cli.HERE/"app-one.json").read_text())
            stock={k:v for k,v in original["samples"][0]["vm"].items() if k.startswith("cairo_level_tests::")}
            assert samples[0]["sha256"]==hashlib.sha256(json.dumps(stock,sort_keys=True).encode()).hexdigest()
        print(name,*[round(statistics.median(s[k] for s in samples if s["arm"]==a))
                     for k in ("us","rss_bytes","wall") for a in "AB"])
    return meta


if __name__=="__main__":
    folder=HERE/"release"
    if "--measure" in sys.argv:
        run(folder,{arm:WORK/k for arm,k in zip("AB",PINS)})
    verify(folder,PINS.values())
