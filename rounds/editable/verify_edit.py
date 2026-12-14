"""Compare three versions of the default setter with stock upstream."""
from pathlib import Path
from statistics import median
import json
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"bulkrefresh"))
import verify as v
import driver

v.RESULTS=HERE/"results"
v.SEEDS=list(range(1001,1025,3))
v.ARMS["D"]=v.ARMS["C"]
v.ARMS["C"]=("editable","caller")
v.PINS["editable"]="12d7258afc9464cbbebf34f9f32fc9a17c297410"
previous=HERE.parent/"bulkrefresh/results"


def verify_row(row):
    seed=row["seed"]
    assert row["order"]==v.order(seed)
    assert set(row["fresh"])==set(row["meta"])==set(row["order"])
    for k,ref in row["fresh"].items():
        v.check(row["meta"][k],*v.ARMS[k])
        xs=[s for a,s in zip(row["order"],row["samples"],strict=True) if a==k]
        assert len(xs)==(2 if seed else 4)
        v.cycle.validate(dict(mode="cycle",steps=12,seed=seed,source=v.cycle.digest(v.cycle.HERE/"client.rs"),
                              fresh=ref,samples=xs if not seed else xs*2))
    if seed:
        assert len({tuple(t[4] for t in row["fresh"][k]["values"]) for k in "BCD"})==1


v.verify_row=verify_row


def review():
    rows=[v.load("cycle"+str(i)) for i in v.SEEDS]
    old=json.loads((previous/"cycle967.json").read_text())
    control=v.load("cycle0")
    meta=rows[0]["meta"]
    for seed,row in zip([0,*v.SEEDS],[control,*rows],strict=True):
        assert row["seed"]==seed
        verify_row(row)
        for k,rec in row["meta"].items():
            assert rec==meta[k] and rec["machine"]==old["meta"]["A"]["machine"]
            if k!="C":
                assert rec==old["meta"]["C" if k=="D" else k]
    errors=v.load("errors-editable")
    v.check(errors["info"],"editable","errors")
    assert errors["info"]["machine"]==meta["C"]["machine"]
    assert errors["info"]["libraries"]==meta["C"]["libraries"]
    assert errors["fresh"]==errors["reuse"]==json.loads((previous/"errors-zenith.json").read_text())["fresh"]
    assert len(errors["fresh"])==120
    for label,metric in [
        ("first_edit",lambda s:s["values"][1][2]/1e6),
        ("body_and_import",lambda s:s["values"][4][2]/1e6),
        ("dependency_edit",lambda s:median(s["values"][i][2] for i in [5,8])/1e6),
        ("undo",lambda s:s["values"][11][2]/1e6),
        ("warm",lambda s:median(v[2] for v in s["values"][1:])/1e6),
        ("warm_total",lambda s:sum(v[2] for v in s["values"][1:])/1e6),
        ("session",lambda s:sum(v[2] for v in s["values"])/1e6),
        ("cold",lambda s:s["values"][0][2]/1e6),
        ("rss",lambda s:s["rss"]/2**20)]:
        ctrl=[metric(s) for s in control["samples"]]
        pairs={k:[median(metric(s) for a,s in zip(r["order"],r["samples"]) if a==k) for r in rows] for k in v.ARMS}
        print(label, "control", round(median(ctrl[::3]),2),round(median(ctrl[1:3]),2),
              "ms or MiB",{k:round(median(x),2) for k,x in pairs.items()},
              "wins",{k:sum(a>b for a,b in zip(pairs[k],pairs["C"])) for k in "ABD"})


if __name__=="__main__":
    if not __debug__:
        raise ValueError("enable assertions")
    mode=sys.argv[1] if len(sys.argv)>1 else "review"
    if mode=="control":
        v.capture(0)
    elif mode=="build":
        for kind in ("caller","errors"):
            driver.build("editable",kind)
    elif mode=="capture":
        for seed in v.SEEDS:
            if not (v.RESULTS/f"cycle{seed}.json").exists():
                v.capture(seed)
    elif mode=="errors":
        v.diagnose("editable")
    else:
        assert mode=="review"
        review()
