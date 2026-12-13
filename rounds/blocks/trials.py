"""Compare identical stack budgets, retaining all successful and failed calls."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
import cases

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"batching"))
import sample
from measure import ENV, PROJECT, WORK, host, digest, parse, revision, diff
import core

TREE=WORK/"blocks"
BINARY=WORK/"blockrun/driver"
ORDER=[1,8,16,16,8,1]


def code(key):
    if key=="app":
        return sample.source()
    if key=="core":
        return ""
    return cases.source(int(key))


def stamp(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()


def pins():
    return dict(**revision(TREE), driver=digest(BINARY), source=digest(HERE/"execute.rs"))


def one(out,key,control):
    record=dict(revision=pins(), machine=host(), key=key, control=control,
                sha=stamp(code(key)), order=[1]*6 if control else ORDER, checks=[], observations={})
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        src=Path(folder)/"cases.cairo"
        src.write_text(code(key))
        jobs=[("cases",code(key).count("#[test]"),[src])]
        if key=="core":
            jobs=[("core",738,["corelib"])]
        elif key=="app":
            jobs.append(("app",87,[PROJECT,"--starknet"]))
        for width in record["order"]:
            row=dict(vm={},statements={})
            for label,count,args in jobs:
                proc=subprocess.run([BINARY,str(width),*args],text=True,capture_output=True,
                                    env=ENV,cwd=TREE,timeout=600)
                if proc.returncode:
                    raise ValueError((key,width,proc.stderr[-2000:],proc.stdout[-1000:]))
                vm=core.counters(proc.stdout) if label=="core" else parse(proc.stdout,count)
                assert not row["vm"].keys()&vm.keys()
                row["vm"].update(vm)
                row["statements"][label]=int(proc.stdout.splitlines()[0].split()[1])
            assert row==record["observations"].setdefault(str(width),row)
            record["checks"].append(stamp(row))
            print(key,width,row["statements"],flush=True)
    assert pins()==record["revision"]
    review(record)
    with out.open("x") as fp:
        json.dump(record,fp,separators=(",",":"),sort_keys=True)
        fp.write("\n")


def review(record):
    assert record["order"]==([1]*6 if record["control"] else ORDER)
    assert record["sha"]==stamp(code(record["key"]))
    rows=record["observations"]
    assert set(rows)==set(map(str,record["order"]))
    assert record["checks"]==[stamp(rows[str(w)]) for w in record["order"]]
    assert record["revision"]["source"]==digest(HERE/"execute.rs")
    a=rows["1"]["vm"]
    for width,row in rows.items():
        changes=list(diff(a,row["vm"]))
        if record["key"]=="core":
            assert len(a)==738
        elif record["key"]=="app":
            assert len(a)==195
        else:
            assert len(a)==200
            # After consuming the first item, a singleton has zero remaining
            # entries. Even an accumulator at its limit therefore passes the
            # guard. Longer zero-filled cold probes fail the bound as intended.
            assert all("_walk_" in n or "_exact_" in n or n.endswith("_cold_1")
                       for n,k,x,y in changes)
            if width!="1":
                assert all(row["vm"][n]["steps"]<v["steps"] for n,v in a.items()
                           if "_walk_" in n and int(n.split("_")[-1])>=33)
    return record


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    for key in sys.argv[1:]:
        dst=HERE/(key+".json")
        if dst.exists():
            d=review(json.loads(dst.read_text()))
            assert d["revision"]==pins()
        else:
            one(dst,"0" if key=="control" else key,key=="control")
