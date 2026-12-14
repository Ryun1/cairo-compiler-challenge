"""Check the unchanged staking utilities and class artifacts in both builds."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from link_driver import HERE, cycle, driver, staking_setup

A = "a34e53e08846f0c69c2657983905ac0af464baf0"
B = "562c46a3c103077859b805a43e0dff6672f5030c"
TREES = {"A": cycle.WORK/"frontier", "B": cycle.WORK/"commission"}
R = 2**128
D = 10000
DOWN = "compute_commission_amount_rounded_down"
UP = "compute_commission_amount_rounded_up"
OTHER = "compute_rewards_rounded_down"


def cases():
    top = R - 1
    for name in (DOWN, UP):
        for x,y in [(0,0), (1,1), (1024,5000), (2001,5000), (10**26,145),
                    (top,0), (top,1), (top,D-1), (top,D), (top,D+1), (top,65535),
                    (R*D//65535,65535), (R*D//65535+1,65535),
                    ((R-1)*D//65535+1,65535)]:
            q=(x*y+(D-1 if name==UP else 0))//D
            yield f"{name} {x} {y}", q
    for x,y,d in [(1024,5000,8192),(top,top,top),(top,top,1)]:
        yield f"{OTHER} {x} {y} {d}", x*y//d


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


def source():
    return {f:cycle.digest(HERE / f) for f in
            ("driver.rs","link_driver.py","stake.py","../contracts/link.py",
             "../../flow/staking_setup.py")}


def pins():
    return {a:dict(**cycle.revision(t),binary=cycle.digest(t/"target/release/cairo-test"),
                   bench=cycle.digest(t/"tests/benches/common/mod.rs")) for a,t in TREES.items()}


def run(exe,tree,path):
    path.mkdir()
    stdin="".join(k+"\n" for k,_ in cases())
    out=subprocess.run([exe,staking_setup.ROOT,path],input=stdin,text=True,cwd=tree,
                       env=cycle.ENV,stdout=subprocess.PIPE,check=True,timeout=300)
    data=json.loads(out.stdout)
    data["project"]=cycle.digest(path/"project.sierra")
    data["ir"]={}
    for f in path.glob("*.txt"):
        name=f.read_text().splitlines()[0]
        if name.startswith("staking::utils::"):
            stage=f.stem.split("-")[-1]
            data["ir"].setdefault(name,{})[stage]=cycle.digest(f)
    for subject in data["classes"].values():
        subject["abi"]=digest(subject["abi"])
        subject["selectors"]={kind:[entry["selector"] for entry in entries]
                              for kind,entries in subject.pop("entries").items()}
    return data


def measure():
    start=pins()
    assert [start[a]["commit"] for a in "AB"]==[A,B]
    data=dict(revisions=start, sources=source(), machine=cycle.host(),
              deps=staking_setup.verify(), drivers={}, runs={}, order=[])
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as tmp:
        root=Path(tmp)
        for a,t in TREES.items():
            libs=driver(t,root/a)
            data["drivers"][a]=dict(libs=libs,binary=cycle.digest(root/a))
        for i,a in enumerate("ABBA"*2):
            current=run(root/a,TREES[a],root/str(i))
            previous=data["runs"].setdefault(a,current)
            assert previous==current
            data["order"].append([a,digest(current)])
            demo=current["samples"][2]
            print(i,a,current["statements"],demo["steps"],demo["gas"],flush=True)
        for a in TREES:
            assert data["drivers"][a]["binary"]==cycle.digest(root/a)
    assert start==pins() and data["deps"]==staking_setup.verify()
    return data


def verify(data):
    assert [data["revisions"][a]["commit"] for a in "AB"]==[A,B]
    assert data["sources"]==source()
    assert data["deps"]["pins"]==json.loads(json.dumps(staking_setup.pins()))
    before,after=[data["runs"][a] for a in "AB"]
    assert data["order"]==[[a,digest(data["runs"][a])] for a in "ABBA"*2]
    assert before["functions"]==535
    for run in (before,after):
        for row,(key,expected) in zip(run["samples"],cases(),strict=True):
            assert row["input"]==key
            assert row["function"]=="staking::utils::"+key.split()[0]
            assert set(row["builtins"])=={"range_check"}
            if expected<R:
                assert row["status"]=="ok" and row["result"]==[str(expected)]
            else:
                assert row["status"]=="panic" and row["result"]
    assert before["ir"].keys()==after["ir"].keys()
    for key,ir in before["ir"].items():
        assert after["ir"][key]["PreOptimizations"]==ir["PreOptimizations"]
        if key.endswith(OTHER):
            assert ir==after["ir"][key]
    assert before["classes"].keys()==after["classes"].keys()
    for name,old in before["classes"].items():
        new=after["classes"][name]
        assert old["abi"]==new["abi"] and old["selectors"]==new["selectors"]
        assert old["selectors"]["EXTERNAL"]
        assert old["unsupported"]==new["unsupported"]
        print(name, "Sierra",old["sierra"],new["sierra"], "CASM",old["words"],new["words"],
              "hash changed",old["hash"]!=new["hash"],"unsupported",new["unsupported"])
    for a,b in zip(before["samples"],after["samples"],strict=True):
        assert a["result"]==b["result"] and a["status"]==b["status"]
        if a["function"].endswith(OTHER):
            assert a==b
        print(a["input"],a["status"],a["steps"],b["steps"],
              a["builtins"]["range_check"],b["builtins"]["range_check"],
              a["holes"],b["holes"],a["gas"],b["gas"])


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    p=argparse.ArgumentParser()
    p.add_argument("--run",type=Path)
    args=p.parse_args()
    dest=args.run or HERE/"stake.json"
    if args.run:
        if dest.exists():
            raise ValueError("Use a fresh path")
        data=measure()
        with dest.open("x") as f:
            json.dump(data,f,indent=2,sort_keys=True)
            f.write("\n")
    verify(json.loads(dest.read_text()))
