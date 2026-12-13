"""Regenerate the extracted sites from the same source or check recorded obligations."""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import validate
from validate import HERE
sys.path.insert(0, str(HERE.parent/"flow"))
import classes
from measure import ENV, WORK, digest, host, revision

TREE = WORK/"radix"
PIN = "c0aa387ee01e84c293d9b4f0400d6df2f17bc973"
BASE = HERE.parent/"radix/classes.json"
TOOLS = ("compile","extract")


def local():
    return {n:digest(HERE/n) for n in (*validate.PROOFS,"extract.rs","compile.rs",
            "validate.py","review.py","../flow/link.py","../flow/classes.py",
            "../flow/signature.py","../incremental/check.py","../radix/classes.json")}


def capture(root):
    source = local()
    rev = revision(TREE)
    assert rev["commit"] == PIN
    recorded = json.loads(BASE.read_text())
    inputs = classes.prepare(WORK.parents[1]/"starknet-zig",root)
    assert inputs == recorded["inputs"]
    for name in TOOLS:
        subprocess.run([sys.executable,HERE.parent/"flow/link.py",TREE,root/name,HERE/(name+".rs")],
                       env=ENV,check=True)
    tools = {name:digest(root/name) for name in TOOLS}
    reports = {}
    files = {}
    for case in (*classes.CASES,*reversed(classes.CASES)):
        path = root/(case+".json")
        with path.open("wb") as f:
            subprocess.run([root/"compile",case,root/case],cwd=TREE,env=ENV,
                           stdout=f,check=True,timeout=180)
        result = validate.extract(root/"extract",path)
        assert reports.setdefault(case,result) == result
        # Ignore serialization order of maps in the class debug data.
        canonical = json.dumps(json.loads(path.read_text()),sort_keys=True).encode()
        sha = hashlib.sha256(canonical).hexdigest()
        assert files.setdefault(case,sha) == sha
        print(case, result["hash"],flush=True)
    assert rev == revision(TREE) and source == local()
    return dict(local=source,compiler=rev,machine=host(),tools=tools,classes=files,reports=reports)


def corrupt(data):
    rows = data["sha256"]["rows"]
    product = next(r for r in rows if r[1]=="bounded_int_mul" and r[3][1].isdecimal()
                   and len(r[4][0])==7 and len(r[4][0][-1])==2)
    shifted = next(r for r in rows if r[3][0].startswith("[ap") and any(
        len(u)==7 and u[1]>0 and u[5]>0 for u in r[4]))
    r = deepcopy(shifted)
    u = next(u for u in r[4] if len(u)==7 and u[1]>0 and u[5]>0)
    for col in (1,5):
        bad = deepcopy(u)
        bad[col] -= 1
        yield "Site.valid "+validate.term(r,bad)
    for bit in range(64):
        bad = deepcopy(product[4][0])
        bad[6][0] = str(int(bad[6][0]) ^ (1<<bit))
        yield "Site.valid "+validate.term(product,bad)
    for words in ([],["1"],[product[4][0][6][0]], [product[4][0][6][0],"1"]):
        bad = deepcopy(product[4][0])
        bad[6] = words
        yield "Site.valid "+validate.term(product,bad)
    for col in range(3):
        row = deepcopy(product)
        row[2][col] = "u128"
        yield "Site.valid "+validate.term(row,row[4][0])
    for col, value in ((0,"[fp + -1024]"), (2,"[fp + -1024] * 1")):
        row = deepcopy(product)
        row[3][col] = value
        yield "Site.valid "+validate.term(row,row[4][0])
    bad = deepcopy(product[4][0])
    bad[2] = "[fp + -1024] * 1"
    yield "Site.valid "+validate.term(product,bad)
    cast = next(r for r in data["sha256"]["casts"] if validate.bounds(r[1])[1]>255)
    for col, value in ((2,"u8"), (4,"[fp + -1024]")):
        bad = deepcopy(cast)
        bad[col] = value
        yield validate.cast_term(bad)


def review(data):
    assert data["local"] == local()
    base = json.loads(BASE.read_text())
    pin = base["revisions"]["B"]
    assert data["compiler"] == {k:v for k,v in pin.items() if k!="driver"}
    assert pin["commit"] == PIN and set(data["tools"]) == set(TOOLS)
    reports = data["reports"]
    assert set(data["classes"]) == set(reports) == set(classes.CASES)
    totals = Counter()
    for name in classes.CASES:
        report = reports[name]
        assert report["hash"] == base["samples"][1]["classes"][name]["compiled_hash"]
        rows = report["rows"]
        stores = [u for r in rows for u in r[-1] if len(u)==7]
        assert len({u[3] for u in stores}) == len(stores)
        stats = Counter(validate.KINDS[r[1]] for r in rows)
        stats.update(casts=len(report["casts"]),stores=len(stores),
                     drops=sum(len(u)==3 for r in rows for u in r[-1]))
        totals.update(stats)
        print(name,dict(stats))
    assert totals == Counter(add=188,sub=119,mul=109,casts=1471,stores=414,drops=48)
    neg = list(corrupt(reports))
    assert len(neg)==len(set(neg))==78
    proof = validate.check([reports[k] for k in classes.CASES],neg)
    assert proof["checked"] == totals["stores"]+totals["drops"]
    assert proof["casts"] == totals["casts"]
    print("Verified",dict(totals),"and",len(neg),"mutations")
    return proof


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--capture",type=Path)
    mode.add_argument("--rebuild",action="store_true")
    parser.add_argument("--receipt",type=Path,default=HERE/"receipt.json")
    args = parser.parse_args()
    if args.capture:
        if args.capture.exists():
            raise ValueError("Use a new path")
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            data = capture(Path(tmp))
        data["proof"] = review(data)
        with args.capture.open("x") as f:
            json.dump(data,f,sort_keys=True,separators=(",",":"))
            f.write("\n")
    else:
        data = json.loads(args.receipt.read_text())
        if args.rebuild:
            with tempfile.TemporaryDirectory(dir=WORK) as tmp:
                fresh = capture(Path(tmp))
            for field in ("compiler","local","classes","reports"):
                assert fresh[field] == data[field], field
        assert data["proof"] == review(data)
