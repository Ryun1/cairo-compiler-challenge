"""Reproduce a production Starknet wrapper call in an isolated runner state."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from link_driver import HERE, cycle, link, staking_setup
import stake

YEAR = 365 * 86400
U = 2**128 - 1
CASES = (
    (0, 3600), (1, 3600), (YEAR//3600, 3600), (10**25, 3600),
    (U, YEAR), (U, 1), (U, 1200), (103, YEAR), (100, YEAR),
    (4, 0), (4, YEAR + 1),
)
NAME = ("staking::reward_supplier::reward_supplier::RewardSupplier::"
        "__wrapper__RewardSupplierImpl__calculate_current_epoch_rewards")


def source():
    return {n:cycle.digest(HERE/n) for n in
            ("entry.py","entry.rs","feeds.cairo","link_driver.py","stake.py",
             "../contracts/link.py","../../flow/staking_setup.py")}


def setup(path):
    config=staking_setup.config()
    assert config.startswith("[crate_roots]\n")
    config=config.replace("[crate_roots]\n",'[crate_roots]\nfeeds = "."\n',1)
    (path/"cairo_project.toml").write_text(config)
    (path/"lib.cairo").write_bytes((HERE/"feeds.cairo").read_bytes())


def link_entry(tree,exe):
    return link(tree,exe,driver=HERE/"entry.rs",extra=("cairo_lang_runner",))


def run(tree,exe,root):
    stdin="".join(f"{mint} {duration}\n" for mint,duration in CASES)
    text=subprocess.check_output([exe,root],cwd=tree,env=cycle.ENV,input=stdin,text=True,timeout=300)
    return json.loads(text)


def measure():
    pins=stake.pins()
    assert [pins[a]["commit"] for a in "AB"]==[stake.A,stake.B]
    deps=staking_setup.verify()
    data=dict(revisions=pins, machine=cycle.host(), deps=deps, sources=source(),
              drivers={},runs={},order=[])
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as temp:
        root=Path(temp)
        setup(root)
        data["config"]=cycle.digest(root/"cairo_project.toml")
        for a,t in stake.TREES.items():
            libs=link_entry(t,root/a)
            data["drivers"][a]=dict(libs=libs,binary=cycle.digest(root/a))
        for a in "ABBA"*2:
            sample=run(stake.TREES[a],root/a,root)
            assert sample==data["runs"].setdefault(a,sample)
            data["order"].append([a,stake.digest(sample)])
            print(a,sample["results"][0],flush=True)
        assert data["config"]==cycle.digest(root/"cairo_project.toml")
        for a in stake.TREES:
            assert data["drivers"][a]["binary"]==cycle.digest(root/a)
    assert pins==stake.pins() and deps==staking_setup.verify() and data["sources"]==source()
    return data


def review(data):
    assert data["sources"]==source()
    assert data["deps"]["pins"]==json.loads(json.dumps(staking_setup.pins()))
    assert [data["revisions"][a]["commit"] for a in "AB"]==[stake.A,stake.B]
    assert data["order"]==[[a,stake.digest(data["runs"][a])] for a in "ABBA"*2]
    assert all(data["runs"][a]["entry"]==NAME for a in "AB")
    before,after=[data["runs"][a]["results"] for a in "AB"]
    for (mint,duration),old,new in zip(CASES,before,after,strict=True):
        assert old["input"]==new["input"]==f"{mint} {duration}"
        assert old["setup"]==new["setup"]=={"Deploy":1,"StorageWrite":4}
        assert old["calls"]==new["calls"]=={"CallContract":2,"GetExecutionInfo":1,"StorageRead":4}
        assert old["output"]==new["output"] and old["status"]==new["status"]
        if 0 < duration <= YEAR:
            total=mint//(YEAR//duration)
            btc=total*25//100
            assert old["status"]=="ok" and old["output"]==[str(total-btc),str(btc)]
        else:
            assert old["status"]=="panic" and old["output"]==[str(int.from_bytes(b"Division by 0","big"))]
        print(old["input"],old["status"],old["steps"],new["steps"],
              old["builtins"],new["builtins"],old["holes"],new["holes"],old["gas"],new["gas"])


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    p=argparse.ArgumentParser()
    p.add_argument("--run",type=Path)
    args=p.parse_args()
    dest=args.run or HERE/"entry.json"
    if args.run:
        if dest.exists():
            raise ValueError("Use a fresh path")
        evidence=measure()
        with dest.open("x") as out:
            json.dump(evidence,out,indent=2,sort_keys=True)
            out.write("\n")
    review(json.loads(dest.read_text()))
