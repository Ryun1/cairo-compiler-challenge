"""Standalone compiler startup, bounded guard walks, and emitted artifacts."""
from pathlib import Path
import hashlib
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"flow"))
from measure import ENV, WORK, digest, host, revision

TREES = dict(A=WORK/"ordermeet", B=WORK/"translated")
PINS = ["172685f8e95b18e93fcb2f56ea1741b6d0eaebe6","4c02e13a8e3e4e784dbc555b6646dffab5b1f04a"]


def inputs():
    yield "branches", (HERE/"sample.cairo").read_text()
    for n in (32, 160):
        args = ",".join(f"v{i}: u64" for i in range(n+1))
        guard = "".join(f"if v{i} > v{i+1} {{return {i};}}\n" for i in range(n))
        yield f"chain{n}", f"pub fn ordered({args}) -> u64 {{\n{guard}if v0 > v{n} {{501}} else {{502}}\n}}\n"
    for n in (16, 300):
        args=",".join(f"v{i}: u64" for i in range(n))
        terms="".join(f"let _x{i}=base+v{i};" for i in range(n))
        yield f"samebase{n}",f"pub fn sum(base:u64,{args})->bool{{if v0>=v{n-1} {{return false;}} {terms} _x0<_x{n-1}}}"
    yield "independent", "\n".join(
        f"pub fn safe{i}(a:u64,b:u64,c:u64)->u64{{if a>b {{return {i};}} if c<b {{return {i+1};}} if c<a {{0}} else {{1}}}}"
        for i in range(128))


def pins():
    return {arm:dict(**revision(t), tools={name:digest(t/"target/release"/name)
                    for name in ("cairo-compile","sierra-compile")}) for arm,t in TREES.items()}


def run():
    data = dict(machine=host(), pins=pins(), patch=digest(HERE/"translate.patch"), workloads={})
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        f = Path(d)/"profile.cairo"
        ir,casm = f.with_suffix(".sierra"),f.with_suffix(".casm")
        for name,src in inputs():
            f.write_text(src)
            w = dict(source=digest(f), samples=[])
            data["workloads"][name] = w
            for arm in "AAAA"+"ABBABAAB"*3:
                t = TREES[arm]
                start = time.perf_counter_ns()
                p = subprocess.Popen([t/"target/release/cairo-compile","-s","--replace-ids",f,ir],env=ENV,cwd=t)
                _,status,r = os.wait4(p.pid,0)
                elapsed = time.perf_counter_ns()-start
                p.returncode = os.waitstatus_to_exitcode(status)
                if p.returncode:
                    raise RuntimeError((name,arm,status))
                subprocess.run([t/"target/release/sierra-compile",ir,casm],check=True,env=ENV,cwd=t)
                result = dict(sierra=digest(ir),casm=digest(casm),lines=len(casm.read_text().splitlines()),
                    guards=len(re.findall(r"^[ui](?:64|128)_(?:overflowing_(?:add|sub)(?:_impl)?|diff)\(",ir.read_text(),re.M)))
                w["samples"].append(dict(arm=arm,cpu_ms=1000*(r.ru_utime+r.ru_stime),
                    rss_bytes=r.ru_maxrss,wall_ms=elapsed/1e6,artifact=result))
            print(name,flush=True)
    assert data["pins"] == pins()
    return data


def review(data):
    assert [data["pins"][k]["commit"] for k in "AB"] == PINS
    assert data["patch"] == digest(HERE/"translate.patch")
    for name,src in inputs():
        w = data["workloads"][name]
        assert w["source"] == hashlib.sha256(src.encode()).hexdigest()
        s = w["samples"]
        assert "".join(r["arm"] for r in s) == "AAAA"+"ABBABAAB"*3
        ref = [s[4]["artifact"],s[5]["artifact"]]
        assert all(r["artifact"] == ref["AB".index(r["arm"])] for r in s)
        for k in ("lines","guards"):
            print(name,k,*[a[k] for a in ref])
        if name == "branches":
            assert [a["guards"] for a in ref] == [12,9]
        if name in ("chain160","samebase300"):
            assert ref[0] == ref[1]
        for k in ("cpu_ms","rss_bytes","wall_ms"):
            x,y = [[r[k] for r in s[4:] if r["arm"] == a] for a in "AB"]
            print(name,k,*map(statistics.median,[x,y]),"cycles down",
                  sum(sum(y[i:i+2])<sum(x[i:i+2]) for i in range(0,len(x),2)))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    p = HERE/"compile.json"
    if "--run" in sys.argv:
        data=run()
        with p.open("x") as f:
            json.dump(data,f,indent=2,sort_keys=True)
            f.write("\n")
    review(json.loads(p.read_text()))
