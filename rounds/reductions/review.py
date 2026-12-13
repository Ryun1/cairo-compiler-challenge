"""Replay the generated source, budget, build pins and all counter movements."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import runpy

HERE=Path(__file__).resolve().parent
gate=runpy.run_path(str(HERE/"check.py"))
from measure import digest, verify


def read(key):
    return json.loads((HERE/(key+".json")).read_text())


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    a,typed,ordinary,library=map(read,("control","typed1","ordinary1","core"))
    assert not verify(a) and a["revisions"]["A"]==a["revisions"]["B"]==typed["revisions"]["A"]
    assert typed==read("typed2") and ordinary==read("ordinary2")
    assert typed["samples"][0]==a["samples"][0]
    assert typed["revisions"]["A"]["commit"]=="cf0b47df83f8ba246eb7a599fabd26fdb3973bf5"
    assert typed["revisions"]["B"]["commit"]=="72a8101ef3e48c10fa4f0ab198434114f6610b33"
    for data,kind,count in ((a,"control",305),(typed,"typed",305),(ordinary,"ordinary",158),(library,"core",738)):
        assert data["machine"]==typed["machine"] and data["kind"]==kind
        assert data["driver"]==digest(HERE.parent/"tail/execute.rs")
        if data is not a:
            assert data["revisions"]==typed["revisions"]
        if kind!="core":
            code=gate["base"].source() if kind=="ordinary" else gate["source"]()
            assert data["source"]==hashlib.sha256(code.encode()).hexdigest()
        assert len(data["samples"][0]["vm"])==count
        assert all(row["budget"]==256 for row in data["samples"])
        delta=verify(data)
        counts=Counter((k,y>x) for n,k,x,y in delta)
        print(kind,[s["statements"] for s in data["samples"][:2]],counts)
        if kind=="typed":
            assert counts==Counter({("steps",True):154,("steps",False):108,("gas",True):174,
                                   ("gas",False):108,("builtin.range_check_builtin",True):154,
                                   ("builtin.range_check_builtin",False):108})
            assert max(y-x for n,k,x,y in delta if k=="steps")==19
            assert ("cases::cases::sum_32_64_count_96","steps",1770,1407) in delta
            for p,q in gate["PAIRS"]:
                for mode in ("sum","stream"):
                    prefix=f"cases::cases::{mode}_{p}_{q}_"
                    assert all(any(n==prefix+f"count_{size}" and k=="steps" and x>y
                                   for n,k,x,y in delta) for size in (32,96))
                    assert all(k=="gas" for n,k,x,y in delta if n==prefix+"first")
        if kind=="ordinary":
            assert {n for n,_,_,_ in delta}=={
                f"cases::cases::{m}_{n}" for m in ("iterated","streaming") for n in (8,32,96)}
            assert all(y<x for _,_,x,y in delta)
            assert ("cases::cases::iterated_96","steps",1764,1405) in delta
        if kind=="core":
            assert not delta


if __name__=="__main__":
    main()
