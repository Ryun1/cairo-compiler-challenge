"""Measure the installed staking wrapper with separately prepared checkpoint state."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"commission"))
from link_driver import cycle, link, staking_setup
import stake

A="d17d6ba682ebdc48c366627e50f845f9db4aac41"
TREES={"A":cycle.WORK/"quantities","B":cycle.WORK/"weighted"}
NAME="staking::staking::staking::Staking::__wrapper__StakingConsensusImpl__get_stakers"
K=2**64
TOP=2**128-1
BASE=10**10
WEIGHT=BASE*75//100
SCALE=10**21


def scenarios():
    yield "empty",0,0,[]
    yield "zero",0,0,[(0,0,1)]
    yield "one",40,0,[(40,0,1)]
    yield "low",K-1,0,[(K-11,0,1),(10,0,1)]
    yield "high",K,0,[(K-10,0,1),(10,0,1)]
    yield "maximum",TOP,0,[(TOP,0,1)]
    yield "filtered",100,0,[(0,0,1),(20,0,0),(100,0,1)]
    yield "residues",10,0,[(3,0,1),(7,0,1)]
    for n in (8,64):
        for scale in (1,SCALE):
            entries=[(i*scale,0,1) for i in range(1,n+1)]
            yield f"base_{n}_{scale}",sum(x for x,_,_ in entries),0,entries
        entries=[(i*SCALE,(i+1)*SCALE,1) for i in range(1,n+1)]
        yield f"both_{n}",sum(x for x,_,_ in entries),sum(y for _,y,_ in entries),entries
    yield "missing_total",0,0,[(1,0,1)]
    yield "overflow",1,0,[(TOP,0,1)]


def payload(total,btc,entries):
    return " ".join(map(str,[total,btc,len(entries),*(x for row in entries for x in row)]))


def response(total,btc,entries):
    values=[]
    for i,(amount,delegated,active) in enumerate(entries,1):
        if not amount or not active:
            continue
        if not total:
            return None
        power=amount*WEIGHT//total + (delegated*(BASE-WEIGHT)//btc if btc else 0)
        if power>TOP:
            return None
        if power:
            values.extend((i,power,1))
    return list(map(str,[len(values)//3,*values]))


def setup(path):
    config=staking_setup.config()
    deps=set(re.findall(r'^(discriminator = "starkware_utils [^"]+")$',config,re.M))
    [external]=deps
    assert config.startswith("[crate_roots]\n")
    config=config.replace("[crate_roots]\n",'[crate_roots]\nledger = "."\n',1)
    config+='\n[config.override.ledger]\nname = "ledger"\nedition = "2024_07"\n'
    config+='\n[config.override.ledger.dependencies.starkware_utils]\n'+external+"\n"
    (path/"cairo_project.toml").write_text(config)
    (path/"lib.cairo").write_bytes((HERE/"ledger.cairo").read_bytes())


def client(tree,exe):
    return link(tree,exe,driver=HERE/"ledger.rs",extra=("cairo_lang_runner",))


def run(tree,exe,root,traces=None):
    stdin="".join(payload(*items)+"\n" for _,*items in scenarios())
    text=subprocess.check_output([exe,root,*([traces] if traces else [])],cwd=tree,
                    env=cycle.ENV,input=stdin,text=True,timeout=420)
    return json.loads(text)


def sources():
    files=("ledger.py","ledger.rs","ledger.cairo","../commission/link_driver.py",
           "../commission/stake.py","../contracts/link.py","../../flow/staking_setup.py")
    return {k:cycle.digest(HERE/k) for k in files}


def pins():
    return {a:dict(**cycle.revision(t),binary=cycle.digest(t/"target/release/cairo-test"),
                   bench=cycle.digest(t/"tests/benches/common/mod.rs")) for a,t in TREES.items()}


def measure():
    before=pins()
    assert before["A"]["commit"]==A
    deps=staking_setup.verify()
    data=dict(revisions=before,machine=cycle.host(),deps=deps,sources=sources(),
              drivers={},runs={},order=[])
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as temp:
        root=Path(temp)
        setup(root)
        data["config"]=cycle.digest(root/"cairo_project.toml")
        for a,t in TREES.items():
            libs=client(t,root/a)
            data["drivers"][a]=dict(libs=libs,binary=cycle.digest(root/a))
        for a in "ABBA"*2:
            sample=run(TREES[a],root/a,root)
            assert sample==data["runs"].setdefault(a,sample)
            data["order"].append([a,stake.digest(sample)])
            print(a,sample["results"][-3]["steps"],flush=True)
        assert data["config"]==cycle.digest(root/"cairo_project.toml")
        for a in TREES:
            assert data["drivers"][a]["binary"]==cycle.digest(root/a)
    assert before==pins() and deps==staking_setup.verify() and data["sources"]==sources()
    return data


def check(row):
    assert row["entry"]==NAME
    for (name,*items),sample in zip(scenarios(),row["results"],strict=True):
        assert sample["input"]==payload(*items)
        expected=response(*items)
        if expected is not None:
            assert sample["status"]=="ok" and sample["output"]==expected, (name,sample,expected)
        else:
            assert sample["status"]=="panic" and sample["output"], (name,sample)
        if name=="missing_total":
            assert sample["output"]==[str(int.from_bytes(b"Division by 0","big"))]


def review(data):
    assert data["sources"]==sources()
    assert data["deps"]["pins"]==json.loads(json.dumps(staking_setup.pins()))
    assert data["revisions"]["A"]["commit"]==A
    assert data["order"]==[[a,stake.digest(data["runs"][a])] for a in "ABBA"*2]
    for run in data["runs"].values():
        check(run)
    before,after=[data["runs"][a]["results"] for a in "AB"]
    for (name,*_),old,new in zip(scenarios(),before,after,strict=True):
        assert old["setup"]==new["setup"] and old["calls"]==new["calls"]
        assert old["output"]==new["output"] and old["status"]==new["status"]
        print(name,old["status"],old["steps"],new["steps"],old["builtins"],new["builtins"],
              old["holes"],new["holes"],old["gas"],new["gas"])


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    p=argparse.ArgumentParser()
    p.add_argument("--run",type=Path)
    args=p.parse_args()
    dest=args.run or HERE/"ledger.json"
    if args.run:
        if dest.exists():
            raise ValueError("Use a fresh path")
        evidence=measure()
        with dest.open("x") as out:
            json.dump(evidence,out,indent=2,sort_keys=True)
            out.write("\n")
    review(json.loads(dest.read_text()))
