"""Offline Scarb parity on the exact paired source trees."""
import json
from pathlib import Path
import sys
import tempfile
from statistics import median

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
sys.path.insert(0,str(HERE.parent/"flow"))
from measure import WORK, revision, digest, host
from judge import identity, scarb_probes
from downstream import build_scarb, CONFIG


def review(data):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    pins={"A":"f8bc09b8fd32a6452fe9d41485df1f833f7223a9","B":"c3f906e732490ca24d428932a6f84f23cef27417"}
    assert data["judge"]==identity() and data["driver"]==digest(Path(__file__))
    assert data["scarb"]==CONFIG["scarb_commit"]
    assert data["sources"]["A"]==data["sources"]["B"] and "cairo-lang-compiler" in data["sources"]["A"]
    assert all(data["revisions"][k]["commit"]==pins[k] for k in "AB")
    assert "".join(r["arm"] for r in data["samples"])=="ABBA"*8
    prior=json.loads((HERE.parent/"commerce/consumer.json").read_text())
    assert data["machine"]==prior["machine"]
    assert all(data[f]["A"]==prior[f]["A"] for f in ("binary","sources","revisions"))
    assert data["samples"][0]["artifacts"]==prior["samples"][0]["artifacts"]
    for arm in "AB":
        rows=[r for r in data["samples"] if r["arm"]==arm]
        assert all(r["artifacts"]==rows[0]["artifacts"] and len(r["raw"])==16 for r in rows)
        keys=sorted(k for k in rows[0]["metrics"] if k.endswith("wall_ms"))
        assert len(keys)==8
        for k in keys:
            print(arm,k,round(median(r["metrics"][k] for r in rows),2))
        print(arm,rows[0]["artifacts"])


def run():
    trees={"A":WORK/"previous","B":WORK/"confluence"}
    def pins():
        return {k:revision(t) for k,t in trees.items()}
    data=dict(revisions=pins(),judge=identity(),scarb=CONFIG["scarb_commit"],samples=[],
              machine=host(),driver=digest(Path(__file__)),sources={},binary={})
    prior=json.loads((HERE.parent/"commerce/consumer.json").read_text())
    assert prior["revisions"]["A"]==data["revisions"]["A"]
    baseline=WORK/("scarb-"+prior["revisions"]["A"]["tree"])/"target/release/scarb"
    assert digest(baseline)==prior["binary"]["A"]
    bins=dict(A=baseline)
    data["sources"]["A"]=prior["sources"]["A"]
    bins["B"],data["sources"]["B"]=build_scarb(trees["B"])
    data["binary"]={k:digest(p) for k,p in bins.items()}
    for arm in "ABBA"*8:
        row=dict(arm=arm,artifacts={},metrics={},raw={})
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            scarb_probes(bins[arm],Path(tmp),row["metrics"],row["artifacts"],row["raw"],
                         trees[arm]/"corelib/src")
        data["samples"].append(row)
        print(arm,len(data["samples"]),flush=True)
    assert data["revisions"]==pins()
    assert all(digest(bins[k])==data["binary"][k] for k in "AB")
    return data


if __name__=="__main__":
    if len(sys.argv)>1:
        data=run()
        with Path(sys.argv[1]).open("x") as f:
            json.dump(data,f,indent=2,sort_keys=True)
            f.write("\n")
    else:
        data=json.loads((HERE/"consumer.json").read_text())
    review(data)
