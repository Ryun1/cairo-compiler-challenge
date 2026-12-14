"""Measure an unchanged production wrapper with a deterministic oracle."""
import argparse
import json
from math import isqrt
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"commission"))
import entry
from entry import cycle, stake, staking_setup

A="d17d6ba682ebdc48c366627e50f845f9db4aac41"
B="43f3f920f2e76ef99f337bf26613fdee5333e365"
TREES={"A":cycle.WORK/"quantities","B":cycle.WORK/"limbprices"}
NAME=("staking::minting_curve::minting_curve::MintingCurve::"
      "__wrapper__MintingImpl__yearly_mint")
U=2**128-1
K=2**64
CASES=((0,10**27,213),(10**26,10**28,213),(10**26+1,10**28-3,213),
       (10**26,10**28,160),(10**26,10**28,500),(K,K,213),
       (K-1,K+1,213),(U,1,500),(1,U,500),(U,U,0),(U,U,1),
       (U//213,U//213,213),(U//213+1,U//213+1,213),(U,U,500),(U,U,65535))


def sources():
    files=("yearly.py","feeds.cairo","../commission/entry.py","../commission/entry.rs",
           "../commission/link_driver.py","../commission/stake.py","../contracts/link.py",
           "../../flow/staking_setup.py")
    return {k:cycle.digest(HERE/k) for k in files}


def driver():
    text=(HERE/"../commission/entry.rs").read_text()
    for src,dst in (('["get_epoch_info", "yearly_mint"]','["get_current_total_staking_power"]'),
                    ("feeds::prepare_rewards","feeds::prepare_curve"),(entry.NAME,NAME)):
        assert text.count(src)==1
        text=text.replace(src,dst)
    return text


def client(tree,exe):
    with tempfile.TemporaryDirectory() as temp:
        source=Path(temp)/"curve.rs"
        source.write_text(driver())
        return entry.link(tree,exe,driver=source,extra=("cairo_lang_runner",))


def run(tree,exe,root):
    stdin="".join(f"{stake} {supply} {rate}\n" for stake,supply,rate in CASES)
    text=subprocess.check_output([exe,root],cwd=tree,env=cycle.ENV,input=stdin,text=True,timeout=300)
    return json.loads(text)


def check(row):
    assert row["entry"]==NAME
    for (staked,supply,rate),sample in zip(CASES,row["results"],strict=True):
        assert sample["input"]==f"{staked} {supply} {rate}"
        assert sample["setup"]=={"Deploy":1,"StorageWrite":4}
        assert sample["calls"]=={"CallContract":1,"StorageRead":4}
        full=isqrt(staked*supply)*rate
        if full>U:
            expected="panic",[str(int.from_bytes(b"u128_mul Overflow","big"))]
        else:
            expected="ok",[str(full//10000)]
        assert (sample["status"],sample["output"])==expected,(sample,expected)


def configure():
    # Reuse exactly the earlier isolated release setup and A B B A harness.
    entry.HERE=HERE
    entry.source=sources
    entry.link_entry=client
    entry.run=run
    stake.TREES=TREES
    stake.A=A
    stake.B=B


def review(data):
    assert data["sources"]==sources()
    assert data["deps"]["pins"]==json.loads(json.dumps(staking_setup.pins()))
    assert [data["revisions"][a]["commit"] for a in "AB"]==[A,B]
    assert data["order"]==[[a,stake.digest(data["runs"][a])] for a in "ABBA"*2]
    for row in data["runs"].values():
        check(row)
    before,after=[data["runs"][a]["results"] for a in "AB"]
    for old,new in zip(before,after,strict=True):
        print(old["input"],old["status"],old["steps"],new["steps"],old["builtins"],
              new["builtins"],old["holes"],new["holes"],old["gas"],new["gas"])


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    p=argparse.ArgumentParser()
    p.add_argument("--run",type=Path)
    args=p.parse_args()
    dest=args.run or HERE/"yearly.json"
    if args.run:
        if dest.exists():
            raise ValueError("Use a fresh path")
        configure()
        data=entry.measure()
        with dest.open("x") as fp:
            json.dump(data,fp,indent=2,sort_keys=True)
            fp.write("\n")
    review(json.loads(dest.read_text()))
