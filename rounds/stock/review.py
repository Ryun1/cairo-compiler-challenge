"""Verify direct measurements on both releases and cross-link the integrated samples."""
from collections import Counter
from contextlib import chdir
from pathlib import Path
import hashlib
import json
import subprocess
import sys

HERE=Path(__file__).resolve().parent
SYS=HERE.parent
sys.path.insert(0,str(SYS/"flow"))
from measure import digest,verify,diff
import classes,signature,scaling

PINS=["5972a12ede7ef3e197da187f10c5ff20ca47278b","c8dca1b63e233152403504109340fd9989e9f4c2"]
SUITES={"app":("language/examples.py",146),"balances":("balanceplan/fixtures.py",405),
        "tables":("rematerialize/fixtures.py",120),"siblings":("loopfamily/fixtures.py",231)}


def read(name):
    return json.loads((HERE/(name+".json")).read_text())


def totals(a,b,prefix):
    names={n for n in a if n.startswith(prefix)}
    changes=list(diff({n:a[n] for n in names},{n:b[n] for n in names}))
    print(prefix,len(names),Counter((k,y>x) for _,k,x,y in changes))
    for f in ("steps","gas","builtin.range_check_builtin","holes"):
        print(f,*[sum(r[n].get(f,0) for n in names) for r in (a,b)])
    print("costlier",[(n,x,y) for n,k,x,y in changes if k=="steps" and y>x][:6])


def check():
    if not __debug__:
        raise ValueError("Enable assertions")
    before,after=read("link"),read("../equinox/link")
    links=dict(A=before,B=after)
    pins={a:{k:v for k,v in rec["compiler"].items() if k!="libs"} for a,rec in links.items()}
    assert [pins[a]["commit"] for a in "AB"]==PINS
    assert before["machine"]==after["machine"]
    for tree,record in zip((HERE,SYS/"equinox"),links.values()):
        assert record["launcher"]==digest(tree/"link.py")
        assert record["source"]==digest(SYS/"assembly/consumers.py")
        for field in ("classes","signature"):
            assert record[field]["driver"]==digest(SYS/"flow"/(field+".rs"))
    def pinned(name,row):
        assert row["machine"]==before["machine"]
        for k in "AB":
            pin=dict(pins[k])
            if name in ("classes","signature"):
                pin.pop("binary")
                pin["driver"]=links[k][name]["binary"]
            assert row["revisions"][k]==pin
    for name,(source,n) in SUITES.items():
        row=read(name+"-one")
        pinned(name,row)
        assert row==read(name+"-two")
        with chdir((SYS/source).parent):
            code=subprocess.check_output([sys.executable,"-c",
                "import runpy,sys;sys.stdout.write(runpy.run_path(sys.argv[1])['source']())",SYS/source])
        assert row["source"]==hashlib.sha256(code).hexdigest()
        changes=verify(row)
        a,b=[s["vm"] for s in row["samples"][:2]]
        assert len(a)==n and row["application"]==(name=="app")
        integrated=read("../equinox/"+name+"-one")
        assert integrated["source"]==row["source"] and integrated["samples"][1]["vm"]==b
        print(name,Counter((k,y>x) for _,k,x,y in changes))
        if name=="app":
            control=read("control")
            assert row["application"]==control["application"]==integrated["application"]
            assert control["machine"]==row["machine"] and control["source"]==row["source"]
            assert control["revisions"]["A"]==control["revisions"]["B"]==pins["A"]
            assert not verify(control) and control["samples"][0]==row["samples"][0]
            for prefix,size in [("cairo_level_tests::",87),("cases::",59)]:
                assert sum(n.startswith(prefix) for n in a)==size
                totals(a,b,prefix)
    for name in ("signature","classes","scaling"):
        row=read(name+"-one")
        pinned(name,row)
        assert row==read(name+"-two")
        integrated=read("../equinox/"+name+"-one")
        for key in ("upstream","workload","inputs","jezero","local"):
            assert row.get(key)==integrated.get(key)
        if name=="signature":
            signature.review(row)
            control=read("sigcontrol")
            assert control["machine"]==row["machine"] and control["inputs"]==row["inputs"]
            assert control["revisions"]["A"]==control["revisions"]["B"]==row["revisions"]["A"]
            for mode in signature.MODES:
                assert not verify(dict(samples=control[mode]))
                assert control[mode][0]==row[mode][0]
                assert row[mode][1]==integrated[mode][1]
        elif name=="classes":
            classes.review(row)
            assert row["samples"][1]==integrated["samples"][1]
        else:
            verify(row)
            assert row["workload"]==hashlib.sha256(scaling.source().encode()).hexdigest()
            assert row["upstream"]==read("../flow/budget-vm")["upstream"]
            assert len(row["samples"][0]["vm"])==len(scaling.COUNTS)*len(scaling.OPS)
            assert row["samples"][1]==integrated["samples"][1]
            for sample in row["samples"][:2]:
                for op in scaling.OPS:
                    samples=[sample["vm"][f"cairo_level_tests::scaling::{op}_{i}"] for i in scaling.COUNTS]
                    if op=="read":
                        for item,i in zip(samples,scaling.COUNTS):
                            assert item["syscall.StorageRead"]-samples[0]["syscall.StorageRead"]==2*i
                        print("read",sample["arm"],samples[-1])
                    else:
                        costs=scaling.slopes(samples)
                        assert [costs["syscall."+k] for k in ("CallContract","StorageRead","StorageWrite","EmitEvent")]==[1,4,4,1]
                        print("transfer",sample["arm"],costs)
    for name in ("pool","yearly","ledger"):
        subprocess.run([sys.executable,HERE/"contracts.py",name],check=True)
        direct=read(name)
        combined=read("../equinox/"+name)
        assert direct["deps"]==combined["deps"] and direct["sources"]==combined["sources"]
        assert direct["runs"]["B"]==combined["runs"]["B"]


if __name__=="__main__":
    check()
