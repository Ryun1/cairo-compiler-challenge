"""Compile an independent Starknet fee example, then check its division bytecode."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/"flow"), str(HERE.parent/"division")]
from measure import WORK, ENV, host, revision, digest
import check_division
import link

TEMP = WORK/"elisionrun"
BASE = WORK/"outputs"
TEST = WORK/"elision"
DRIVERS = {"A": WORK/"outputs-classes", "B": TEMP/"contract"}
EXTRACT = TEMP/"extract"


def sources():
    files = ("fees/cairo_project.toml", "fees/lib.cairo", "check_fees.py",
             "../flow/classes.rs", "../flow/link.py", "../incremental/check.py",
             "../division/extract.rs", "../division/check_division.py",
             "../validation/validate.py") + tuple("../division/"+x for x in check_division.SOURCES)
    return {n:digest(HERE/n) for n in files}


def build():
    TEMP.mkdir(exist_ok=True)
    old = (HERE.parent/"flow/classes.rs").read_text()
    mark = "    let extracted = class."
    assert old.count(mark)==1
    driver = old.replace(mark, """
    std::fs::write(&args[3], serde_json::to_vec(&class).unwrap()).unwrap();
    let extracted = class.""")
    path = TEMP/"emit.rs"
    path.write_text(driver)
    link.link(TEST,DRIVERS["B"],path)
    link.link(TEST,EXTRACT,HERE.parent/"division/extract.rs")


def collect():
    def pins():
        return {k:dict(**revision(t),binary=digest(DRIVERS[k])) for k,t in (("A",BASE),("B",TEST))}
    result = dict(sources=sources(),extract=digest(EXTRACT),machine=host(),revisions=pins(),samples=[])
    reports = []
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        for arm in "ABBA":
            tree = BASE if arm=="A" else TEST
            output = Path(tmp)/f"out{len(reports)}.json"
            args = [DRIVERS[arm],"fees",HERE/"fees"]
            if arm=="B":
                args.append(output)
            row = json.loads(subprocess.check_output(args,cwd=tree,env=ENV,timeout=90))
            result["samples"].append(dict(arm=arm,**row))
            if arm=="B":
                reports.append(check_division.extract(EXTRACT,output))
    assert len(reports)==2 and reports[0]==reports[1]
    assert pins()==result["revisions"] and result["sources"]==sources()
    assert result["extract"]==digest(EXTRACT)
    result["report"]=reports[0]
    return result


def check(result):
    assert result["sources"]==sources()
    a,b,c,d = result["samples"]
    assert a==d and b==c and a["arm"]=="A" and b["arm"]=="B"
    assert a["abi"] and a["abi"]==b["abi"]
    assert a["unsupported"] is None and b["unsupported"] is None
    def selectors(s):
        return {k:[row["selector"] for row in v] for k,v in s["entries"].items()}
    assert selectors(a)==selectors(b) and len(selectors(a)["EXTERNAL"])==3
    report = result["report"]
    assert report["hash"]==b["compiled_hash"] and report["hash"]!=a["compiled_hash"]
    print("Sierra words",a["sierra"],b["sierra"],"CASM words",a["bytecode"],b["bytecode"])
    assert len(report["rows"])==2
    for r in report["rows"]:
        assert r["cells"][2]=="10000" and r["types"][0]=="u128"
    return check_division.check([report],negative=True)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    parser=argparse.ArgumentParser()
    parser.add_argument("--build",action="store_true")
    parser.add_argument("--write",type=Path)
    parser.add_argument("--rebuild",action="store_true")
    args=parser.parse_args()
    if args.build:
        build()
    if args.write:
        data=collect()
        data["proof"]=check(data)
        with args.write.open("x") as f:
            json.dump(data,f,sort_keys=True,indent=2)
            f.write("\n")
    else:
        data=json.loads((HERE/"contract.json").read_text())
        assert data.pop("proof")==check(data)
        if args.rebuild:
            other=collect()
            for key in ("samples","report","sources"):
                assert data[key]==other[key]
            for arm in "AB":
                assert data["revisions"][arm]["tree"]==other["revisions"][arm]["tree"]
