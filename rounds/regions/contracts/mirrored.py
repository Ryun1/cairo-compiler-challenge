"""Fresh process comparison with reversed positions to expose wall-time instability."""
import os
from pathlib import Path
from statistics import median
import sys
import tempfile

from measure_size import TREES, HERE, cycle, execute, link, pin_cli, read, save, staking_setup


def run(path):
    ref=read(path.with_name("projects.json"))
    project=staking_setup.verify()
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as d:
        root=Path(d)
        meta=dict(machine=cycle.host(), revisions=pin_cli(), project=project,
                  script=cycle.digest(Path(__file__)),
                  harness=cycle.digest(HERE/"measure_size.py"),libs={},binaries={},samples={})
        for k,t in TREES.items():
            exe=root/(k+"-time")
            meta["libs"][k]=link(t,exe,compact=(k=="B"))
            meta["binaries"][k]=cycle.digest(exe)
        assert meta["libs"]==ref["libs"] and meta["revisions"]==ref["revisions"]
        for case in ("app","stake"):
            rows=[]
            for arm in "BAAB"*5:
                load=os.getloadavg()
                row=execute(root,arm,case)
                print(case,arm,load[0],row["us"],row["wall"],flush=True)
                rows.append(dict(**row,load=load))
            meta["samples"][case]=rows
        assert pin_cli()==meta["revisions"] and staking_setup.verify()==project
        assert all(cycle.digest(root/(a+"-time"))==h for a,h in meta["binaries"].items())
    save(path,meta)


def metric(rows,key,scale):
    a,b=(median(r[key] for r in rows if r["arm"]==arm)/scale for arm in "AB")
    wins=sum(rows[i][key]+rows[i+3][key]<rows[i+1][key]+rows[i+2][key]
             for i in range(0,20,4))
    return f"{a:.2f} → {b:.2f} ({100*(b/a-1):+.2f}%, {wins}/5)"


def verify(path):
    data=read(path)
    ref=read(path.with_name("projects.json"))
    assert data["script"]==cycle.digest(Path(__file__))
    assert data["harness"]==cycle.digest(HERE/"measure_size.py")
    for key in ("machine","revisions","project","libs"):
        assert data[key]==ref[key]
    for case in ("app","stake"):
        rows=data["samples"][case]
        assert "".join(r["arm"] for r in rows)=="BAAB"*5
        for row in rows:
            assert all(row[k]==ref["samples"][case][0][k] for k in
                       ("functions","statements","sierra","canonical"))
            assert len(row["load"])==3 and min(row["load"])>=0
            assert 0<row["compiler"]<=row["wall"]*1000 and min(row["us"],row["rss_bytes"])>0
        print("|",case,"|"," | ".join(metric(rows,k,scale) for k,scale in
              (("compiler",10**6),("us",1000),("rss_bytes",2**20),("wall",1000))),"|")
        print("load",min(r["load"][0] for r in rows),max(r["load"][0] for r in rows))


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    path=HERE/"mirrored.json"
    if len(sys.argv)>1:
        path=Path(sys.argv[1])
        run(path)
    verify(path)
