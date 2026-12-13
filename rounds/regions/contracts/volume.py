"""Check allocation traffic through the entire unmodified compiler."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from measure_size import (APP, BASE, FINAL, HERE, TREES, cycle, link, pin_cli, read, reduction,
                          save, staking_setup)


def instrument(driver, stop):
    alloc = (HERE.parent / "relationindex/traffic.rs").read_text()
    meter = alloc[alloc.index("struct Meter;"):alloc.index("fn run(")]
    src = driver.read_text()
    start = "let start = Instant::now();"
    assert src.count(start) == src.count(stop) == 1
    src = src.replace(start, start+"""
        let before = (CALLS.load(Relaxed), BYTES.load(Relaxed));""")
    src = src.replace(stop, stop+"""
        let requested = BYTES.load(Relaxed) - before.1;
        let calls = CALLS.load(Relaxed) - before.0;
        println!("{calls} {requested}");""")
    return src+"\nuse std::alloc::{GlobalAlloc, Layout, System};\n" + \
        "use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};\n" + meter


def driver():
    return instrument(HERE / "client.rs", "let elapsed = start.elapsed().as_nanos();")


def metadata():
    return dict(script=cycle.digest(Path(__file__)),
                driver=hashlib.sha256(driver().encode()).hexdigest())


def run(path):
    original = pin_cli()
    project = staking_setup.verify()
    assert list(r["commit"] for r in original.values()) == [BASE,FINAL]
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as d:
        root=Path(d)
        source=root/"volume.rs"
        source.write_text(driver())
        libs={k:link(tree,root/k,driver=source) for k,tree in TREES.items()}
        data=dict(**metadata(),libs=libs,revisions=original,project=project,machine=cycle.host(),
                  binaries={k:cycle.digest(root/k) for k in TREES},samples={})
        for case, folder in (("app",APP),("stake",staking_setup.ROOT)):
            rows=[]
            for arm in "ABBA":
                output=subprocess.run([root/arm,case,folder,root],cwd=TREES[arm],env=cycle.ENV,
                                      capture_output=True,check=True,text=True,timeout=300)
                calls,requested=map(int,output.stdout.split())
                print(case,arm,calls,requested,flush=True)
                rows.append(dict(arm=arm,calls=calls,requested=requested,
                                 sierra=cycle.digest(root/"original.sierra"),
                                 canonical=cycle.digest(root/"program.sierra")))
                for name in ("original.sierra","program.sierra"):
                    (root/name).unlink()
            data["samples"][case]=rows
        assert {k:cycle.digest(root/k) for k in TREES}==data["binaries"]
    assert original==pin_cli() and project==staking_setup.verify()
    save(path,data)


def verify(path):
    data=read(path)
    ref=read(path.with_name("projects.json"))
    assert all(data[k]==v for k,v in metadata().items())
    for key in ("libs","revisions","project","machine"):
        assert data[key]==ref[key]
    for case in ("app","stake"):
        rows=data["samples"][case]
        assert "".join(row["arm"] for row in rows)=="ABBA"
        for key in ("sierra","canonical"):
            assert all(row[key]==ref["samples"][case][0][key] for row in rows)
        assert all(min(row["calls"],row["requested"])>0 for row in rows)
        print("|",case,"|"," | ".join(reduction(rows,lambda r:r[k])
              for k in ("calls","requested")),"|")


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    path=HERE/"volume.json"
    if len(sys.argv)>1:
        path=Path(sys.argv[1])
        run(path)
    verify(path)
