"""Total default-call allocator traffic with the original 87 application tests."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from measure_runner import HERE, TREES, cli, cycle, link, pins, read, save
from volume import instrument, reduction


def driver():
    return instrument(HERE/"client.rs", "let ns = start.elapsed().as_nanos();")


def metadata():
    return dict(script=cycle.digest(Path(__file__)),
                driver=hashlib.sha256(driver().encode()).hexdigest(),
                harness=cycle.digest(HERE.parent/"contracts/volume.py"))


def run(path):
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as tmp:
        root=Path(tmp)
        source=root/"meter.rs"
        source.write_text(driver())
        libs={k:link(tree,root/k,driver=source,extra={"cairo_lang_runner","sha2"})
              for k,tree in TREES.items()}
        data=dict(**metadata(),libs=libs,revisions=pins(),machine=cycle.host(),
                  binaries={k:cycle.digest(root/k) for k in TREES},samples=[])
        for arm in "ABBA":
            proc=subprocess.run([root/arm,"run",cli.PROJECT],env=cycle.ENV,cwd=TREES[arm],
                                text=True,capture_output=True,check=True,timeout=500)
            stats=[list(map(int,line.split())) for line in proc.stdout.splitlines()]
            output=[json.loads(line.removeprefix("receipt "))[:6]
                    for line in proc.stderr.splitlines()]
            digest=hashlib.sha256(json.dumps(output,separators=(",",":")).encode()).hexdigest()
            assert len(stats)==len(output)==87
            data["samples"].append(dict(arm=arm,stats=stats,outputs=digest))
            print(arm,len(stats),sum(r[1] for r in stats),flush=True)
        assert data["revisions"]==pins()
        assert data["binaries"]=={k:cycle.digest(root/k) for k in TREES}
    save(path,data)


def verify(path):
    data=read(path)
    ref=read(path.with_name("run.json"))
    assert all(data[k]==v for k,v in metadata().items())
    for key in ("libs","revisions","machine"):
        assert data[key]==ref[key]
    rows=data["samples"]
    assert "".join(r["arm"] for r in rows)=="ABBA"
    for row in rows:
        assert row["outputs"]==ref["samples"][0]["outputs"]
        assert len(row["stats"])==87
        assert all(len(s)==2 and min(s)>0 for s in row["stats"])
    for label,part in (("first",slice(1)),("others",slice(1,None)),("all",slice(None))):
        print("|",label,"|"," | ".join(reduction(rows,lambda r:sum(s[k] for s in r["stats"][part]))
                for k in (0,1)),"|")


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    path=HERE/"requests.json"
    if len(sys.argv)>1:
        path=Path(sys.argv[1])
        run(path)
    verify(path)
