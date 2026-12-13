"""Replay division and chain certificates against the previous class inventory."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile

from check_division import HERE, SOURCES, check, extract

sys.path.insert(0,str(HERE.parent/"flow"))
import classes
from measure import ENV, WORK, digest, host, revision

TREE = WORK/"radix"
BASE = HERE.parent/"validation/receipt.json"
TOOLS = {"compile":"../validation/compile.rs","extract":"extract.rs"}


def local():
    return {n:digest(HERE/n) for n in (*SOURCES,*TOOLS.values(),"review.py","check_division.py",
            "../validation/receipt.json","../validation/validate.py","../flow/link.py",
            "../flow/classes.py","../flow/signature.py","../incremental/check.py")}


def capture(root):
    source = local()
    pin = json.loads(BASE.read_text())
    assert revision(TREE) == pin["compiler"]
    inputs = classes.prepare(WORK.parents[1]/"starknet-zig",root)
    assert inputs == json.loads((HERE.parent/"radix/classes.json").read_text())["inputs"]
    for name,file in TOOLS.items():
        subprocess.run([sys.executable,HERE.parent/"flow/link.py",TREE,root/name,HERE/file],
                       env=ENV,check=True)
    reports = {}
    for case in (*classes.CASES,*reversed(classes.CASES)):
        path = root/(case+".json")
        with path.open("wb") as f:
            subprocess.run([root/"compile",case,root/case],cwd=TREE,env=ENV,
                           stdout=f,check=True,timeout=180)
        canonical = json.dumps(json.loads(path.read_text()),sort_keys=True).encode()
        assert pin["classes"][case] == hashlib.sha256(canonical).hexdigest()
        result = extract(root/"extract",path)
        assert reports.setdefault(case,result) == result
        print(case,len(result["rows"]),flush=True)
    assert source == local() and revision(TREE)==pin["compiler"]
    return dict(local=source,compiler=pin["compiler"],machine=host(),
                tools={name:digest(root/name) for name in TOOLS},reports=reports)


def review(data):
    pin = json.loads(BASE.read_text())
    assert data["local"] == local() and data["compiler"] == pin["compiler"]
    assert data["compiler"]["commit"] == "c0aa387ee01e84c293d9b4f0400d6df2f17bc973"
    assert set(data["reports"]) == set(classes.CASES)
    reports = []
    for name in classes.CASES:
        report = data["reports"][name]
        old = pin["reports"][name]
        assert report["hash"] == old["hash"]
        assert len(report["rows"]) == old["counts"].get("bounded_int_div_rem",0)
        reports.append(report)
    proof = check(reports,negative=True)
    assert proof["stats"] == [{}]*5 + [
        dict(sites=167,length_1=95,length_2=9,length_3=18,quotient=11,remainder=34),
        dict(sites=174,length_1=108,length_2=12,length_3=14,quotient=7,remainder=33)]
    print(proof["stats"],proof["mutations"],flush=True)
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
            assert fresh["reports"] == data["reports"]
        assert data["proof"] == review(data)
