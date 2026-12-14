"""Capture the ordinary deployed classes and direct reward calculations without the fixture."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

from pool import A,B,HERE,TREES,POOL,K,M,C,configure,cycle,entry,stake,staking_setup,encode,error

sys.path.insert(0,str(HERE.parent/"weighted"))
import project

CURVE="staking::minting_curve::minting_curve::MintingCurve"
ORIGINAL=stake.cases


def client(tree,exe):
    original=(HERE/"../commission/driver.rs").read_text()
    marker='        "staking::staking::staking::Staking",'
    assert original.count(marker)==1
    body=original.replace(marker,marker+f'\n        "{CURVE}",\n        "{POOL}",')
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"classes.rs"
        path.write_text(body)
        return entry.link(tree,exe,driver=path,extra=("cairo_lang_runner",))


def cases():
    yield from ORIGINAL()
    for d in (0,1,2,10**16,K-1,K,K+1,10**23,C-1,C,C+1,M):
        for x,y in ((0,0),(10**24,10**19),(M,d),(M,M),(M,K),(M,K+1)):
            yield f"{stake.OTHER} {x} {y} {d}",x*y//d if d else None


def sources():
    files=("project_check.py","pool.py","../weighted/project.py","../weighted/ledger.py",
           "../commission/driver.rs","../commission/link_driver.py","../commission/stake.py",
           "../contracts/link.py","../../flow/staking_setup.py")
    return {k:cycle.digest(HERE/k) for k in files}


def measure():
    configure()
    project.A=A
    project.TREES=TREES
    project.pins=stake.pins
    project.sources=sources
    stake.cases=cases
    stake.driver=client
    return project.measure()


def review(data):
    assert data["sources"]==sources()
    assert [data["revisions"][a]["commit"] for a in "AB"]==[A,B]
    assert data["deps"]["pins"]==json.loads(json.dumps(staking_setup.pins()))
    assert data["order"]==[[arm,stake.digest(data["runs"][arm])] for arm in "ABBA"]
    before,after=[data["runs"][a] for a in "AB"]
    assert before["classes"].keys()==after["classes"].keys()
    assert {POOL,CURVE}<=before["classes"].keys()
    for a,b,(key,target) in zip(before["samples"],after["samples"],cases(),strict=True):
        assert a["input"]==b["input"]==key
        assert a["result"]==b["result"] and a["status"]==b["status"]
        if not key.startswith(stake.OTHER):
            assert a==b
            continue
        if target is None:
            expected="panic",[encode(b"Division by 0")]
        elif target>M:
            expected="panic",error()
        else:
            expected="ok",[str(target)]
        assert (a["status"],a["result"])==expected
        print(key,a["status"],a["steps"],b["steps"],a["builtins"],b["builtins"],
              a["holes"],b["holes"],a["gas"],b["gas"])
    for name,old in before["classes"].items():
        new=after["classes"][name]
        assert old["abi"]==new["abi"] and old["selectors"]==new["selectors"]
        assert old["unsupported"]==new["unsupported"]==None
        print(name,"Sierra",old["sierra"],new["sierra"],"CASM",old["words"],new["words"],
              "hash changed",old["hash"]!=new["hash"])


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    p=argparse.ArgumentParser()
    p.add_argument("--run",type=Path)
    args=p.parse_args()
    dest=args.run or HERE/"project.json"
    if args.run:
        if dest.exists():
            raise ValueError("Use a fresh path")
        data=measure()
        with dest.open("x") as fp:
            json.dump(data,fp,indent=2,sort_keys=True)
            fp.write("\n")
    review(json.loads(dest.read_text()))
