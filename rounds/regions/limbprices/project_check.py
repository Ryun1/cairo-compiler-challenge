"""Normal staking and minting curve deployments without the oracle."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

from yearly import A,B,HERE,TREES,configure,cycle,entry,stake,staking_setup

sys.path.insert(0,str(HERE.parent/"weighted"))
import project

CURVE="staking::minting_curve::minting_curve::MintingCurve"


def client(tree,exe):
    # Keep the original assembly and ABI client, adding one class.
    original=(HERE/"../commission/driver.rs").read_text()
    marker='        "staking::staking::staking::Staking",'
    assert original.count(marker)==1
    body=original.replace(marker,marker+'\n        "'+CURVE+'",')
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"curve.rs"
        path.write_text(body)
        return entry.link(tree,exe,driver=path,extra=("cairo_lang_runner",))


def sources():
    files=("project_check.py","yearly.py","../weighted/project.py",
           "../commission/driver.rs","../commission/link_driver.py","../commission/stake.py",
           "../contracts/link.py","../../flow/staking_setup.py")
    return {k:cycle.digest(HERE/k) for k in files}


def measure():
    configure()
    project.TREES=TREES
    project.pins=stake.pins
    project.sources=sources
    stake.driver=client
    return project.measure()


def review(data):
    assert data["sources"]==sources()
    assert [data["revisions"][a]["commit"] for a in "AB"]==[A,B]
    assert data["deps"]["pins"]==json.loads(json.dumps(staking_setup.pins()))
    assert data["order"]==[[arm,stake.digest(data["runs"][arm])] for arm in "ABBA"]
    before,after=[data["runs"][a] for a in "AB"]
    assert before["classes"].keys()==after["classes"].keys() and CURVE in before["classes"]
    assert before["samples"]==after["samples"]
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
