"""Release ABBA. Time original CLIs and isolate sequential default VM invocations."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "contracts"))
from link import link
from measure_size import cli, core, cycle, read, save

BASE = "c840735f2b1d6b4fae4e3cc8208b0465ed76a32e"
FINAL = "c8c75c7ee8ad519bde73bf870aeb233674e09deb"
NAMES = {"A":"singletons","B":"resident"}
TREES = {k:cycle.WORK/name for k,name in NAMES.items()}
CYCLES = {"audit":1, "run":5, "starknet":5, "core":2}


def pins():
    return {k:dict(**cycle.revision(t),binary=cycle.digest(t/"target/release/cairo-test"))
            for k,t in TREES.items()}


def sources():
    return {s:cycle.digest(HERE/s) for s in
            ("measure_runner.py","client.rs","../contracts/link.py","../contracts/measure_size.py")}


def timed(tree, command, stdout, stderr):
    start = time.perf_counter_ns()
    pid = os.fork()
    if not pid:
        try:
            os.chdir(tree)
            with stdout.open("wb") as out, stderr.open("wb") as err:
                os.dup2(out.fileno(), 1)
                os.dup2(err.fileno(), 2)
                os.execve(command[0], command, cycle.ENV)
        finally:
            os._exit(126)
    _, status, usage = os.wait4(pid, 0)
    wall = (time.perf_counter_ns()-start)//1000
    if status:
        raise ValueError((status,stdout.read_text()[-2000:],stderr.read_text()[-2000:]))
    return dict(wall=wall, us=round((usage.ru_utime+usage.ru_stime)*1e6), rss_bytes=usage.ru_maxrss)


def measure(tmp, arm, case):
    tree = TREES[arm]
    out, err = tmp/"stdout",tmp/"stderr"
    if case == "starknet":
        return dict(arm=arm, **cli.application(tree, out))
    if case == "core":
        stats = timed(tree, [tree/"target/release/cairo-test","--print-resource-usage","corelib"], out, err)
        counters = core.counters(out.read_text())
        return dict(arm=arm, **stats, sha256=core.checksum(counters),size=len(counters))
    stats = timed(tree,[tmp/arm,case,cli.PROJECT],out,err)
    receipts = [json.loads(s.removeprefix("receipt ")) for s in err.read_text().splitlines()]
    assert len(receipts) == len({s[0] for s in receipts}) == 87
    assert all(len(s)==8 and s[7] > 0 and len(s[6])==(64 if case=="audit" else 0)
               for s in receipts)
    def digest(rows):
        return hashlib.sha256(json.dumps(rows, separators=(",",":")).encode()).hexdigest()
    data = dict(arm=arm, names=digest([r[0] for r in receipts]),
                size=len(receipts), first=receipts[0][0],
                outputs=digest([r[:6] for r in receipts]))
    if case == "audit":
        return dict(**data, memory=digest([r[6] for r in receipts]),
                    cells=sum(r[5] for r in receipts))
    return dict(**data, **stats, first_ns=receipts[0][7],
                rest_ns=sum(r[7] for r in receipts[1:]),
                execution_ns=sum(r[7] for r in receipts))


def run(folder):
    if sys.platform != "darwin":
        raise ValueError("Peak RSS uses Darwin units.")
    folder.mkdir(parents=True, exist_ok=True)
    expected = pins()
    assert [expected[k]["commit"] for k in "AB"] == [BASE,FINAL]
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as tmp:
        temp=Path(tmp)
        libs={k:link(tree,temp/k,driver=HERE/"client.rs",extra={"cairo_lang_runner","sha2"})
              for k,tree in TREES.items()}
        drivers={k:cycle.digest(temp/k) for k in TREES}
        for case,cycles in CYCLES.items():
            path=folder/(case+".json")
            if path.exists():
                continue
            rows=[]
            for arm in "ABBA"*cycles:
                row=measure(temp,arm,case)
                print(case,arm,row,flush=True)
                rows.append(row)
            assert pins()==expected and all(cycle.digest(temp/k)==h for k,h in drivers.items())
            save(path,dict(machine=cycle.host(),revisions=expected,libs=libs,drivers=drivers,
                           scripts=sources(),samples=rows))


def fmt(rows,key,scale):
    a,b=(median(r[key] for r in rows if r["arm"]==k) for k in "AB")
    wins=sum(rows[i][key]+rows[i+3][key]>rows[i+1][key]+rows[i+2][key]
             for i in range(0,len(rows),4))
    return f"{a/scale:.2f} → {b/scale:.2f} ({100*(b/a-1):+.2f}%, {wins}/{len(rows)//4})"


def verify(folder):
    proof = subprocess.check_output(["lean","-M1000","-DwarningAsError=true", HERE/"Body.lean"],
                                    text=True)
    assert "sorryAx" not in proof
    for name in ("shifted","composition","hints","fields","writes","names"):
        assert "Resident."+name in proof
    parent=HERE.parent/"singletons"
    control=read(parent/"release/manifest.json")["revisions"]["B"]
    same=read(folder/"audit.json")
    for key in ("commit","tree","cargo_lock","binary"):
        assert same["revisions"]["A"][key]==control[key] or (folder!=HERE and key=="binary")
    assert [same["revisions"][k]["commit"] for k in "AB"]==[BASE,FINAL]
    assert same["revisions"]["A"]["cargo_lock"]==same["revisions"]["B"]["cargo_lock"]
    assert same["scripts"]==sources()
    assert set(same["libs"]["A"])==set(same["libs"]["B"])
    assert same["libs"]["A"]["cairo_lang_runner"]!=same["libs"]["B"]["cairo_lang_runner"]
    actual={}
    for case, cycles in CYCLES.items():
        data=read(folder/(case+".json"))
        for key in ("machine","scripts","libs","revisions"):
            assert data[key]==same[key]
        rows=data["samples"]
        assert "".join(r["arm"] for r in rows)=="ABBA"*cycles
        assert all(r["size"]==(738 if case=="core" else 87) for r in rows)
        if case in ("audit","run"):
            for key in ("outputs","names","first"):
                assert all(r[key]==actual.setdefault(key,r[key]) for r in rows)
        if case=="audit":
            assert len({(r["memory"],r["cells"]) for r in rows})==1
            print("verified", rows[0]["cells"],"cells",rows[0]["first"])
            continue
        if case=="run":
            assert all(0 < r["first_ns"] < r["execution_ns"] <= r["wall"]*1000
                       and r["first_ns"]+r["rest_ns"]==r["execution_ns"] for r in rows)
            print("| VM |"," | ".join(fmt(rows,k,10**6) for k in
                  ("first_ns","rest_ns","execution_ns")),"|")
        else:
            expected=(core.checksum(read(parent/"core.json")["baseline"]) if case=="core"
                      else read(parent/"release/starknet.json")["samples"][0]["sha256"])
            assert all(r["sha256"]==expected for r in rows)
        assert all(min(r["us"],r["rss_bytes"],r["wall"])>0 for r in rows)
        print("|",case,"|"," | ".join(fmt(rows,k,d) for k,d in
              (("us",1000),("rss_bytes",2**20),("wall",1000))),"|")


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path)
    args=parser.parse_args()
    if args.run:
        run(args.run)
    verify(args.run or HERE)
