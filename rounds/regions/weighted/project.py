"""Capture the project's normal classes without any ledger fixture."""
import argparse
import json
from pathlib import Path
import tempfile

from ledger import A, HERE, TREES, cycle, pins, stake, staking_setup


def sources():
    return {name:cycle.digest(HERE/name) for name in
            ("project.py","ledger.py","../commission/driver.rs","../commission/stake.py",
             "../commission/link_driver.py","../contracts/link.py","../../flow/staking_setup.py")}


def measure():
    initial=pins()
    assert initial["A"]["commit"]==A
    deps=staking_setup.verify()
    data=dict(revisions=initial,machine=cycle.host(),deps=deps,sources=sources(),
              drivers={},runs={},order=[])
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as folder:
        root=Path(folder)
        for arm,tree in TREES.items():
            libs=stake.driver(tree,root/arm)
            data["drivers"][arm]=dict(libs=libs,binary=cycle.digest(root/arm))
        for i,arm in enumerate("ABBA"):
            sample=stake.run(root/arm,TREES[arm],root/str(i))
            assert data["runs"].setdefault(arm,sample)==sample
            data["order"].append([arm,stake.digest(sample)])
            print(i,arm,sample["functions"],sample["statements"],flush=True)
        for arm in TREES:
            assert data["drivers"][arm]["binary"]==cycle.digest(root/arm)
    assert initial==pins() and deps==staking_setup.verify() and data["sources"]==sources()
    return data


def review(data):
    assert data["sources"]==sources()
    assert data["revisions"]["A"]["commit"]==A
    assert data["deps"]["pins"]==json.loads(json.dumps(staking_setup.pins()))
    assert data["order"]==[[arm,stake.digest(data["runs"][arm])] for arm in "ABBA"]
    older=json.loads((HERE/"../commission/stake.json").read_text())["runs"]["B"]
    before,after=[data["runs"][arm] for arm in "AB"]
    assert before["samples"]==after["samples"]==older["samples"]
    assert before["ir"].keys()==after["ir"].keys()
    for key,stages in before["ir"].items():
        assert after["ir"][key]==stages
    assert before["classes"].keys()==after["classes"].keys()==older["classes"].keys()
    for name,old in before["classes"].items():
        new=after["classes"][name]
        assert old["abi"]==new["abi"]==older["classes"][name]["abi"]
        assert old["selectors"]==new["selectors"]==older["classes"][name]["selectors"]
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
