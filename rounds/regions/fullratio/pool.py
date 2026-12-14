"""Call the unchanged production Pool query on a simulated checkpoint ledger."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"commission"))
import entry
from entry import cycle, stake, staking_setup

A="1e933725025334772269118f695d0718a5bc0046"
B="7c54ebf09b3c9d7eb2904a89a8e26654cc7c691e"
TREES={"A":cycle.WORK/"linerates","B":cycle.WORK/"fullratio"}
POOL="staking::pool::pool::Pool"
NAME=POOL+"::__wrapper__PoolImpl__get_pool_member_info_v1"
M=2**128-1
K=2**64
C=2**96
CASES=(
    (0,0,0,1),(0,1024,5000,8192),(0,M,M,M),(0,M,0,0),(0,M,M,1),
    (1,M-1,1,1),(1,19,3,7),(7,10**26,10**18,10**23),
    (7,10**26,10**17,K-1),(7,10**26,10**17,K),(7,10**26,10**17,K+1),
    (64,10**18,10**11,10**16),(64,10**26,10**20,10**27),
    (64,10**35,10**24,C),(64,10**35,10**24,C-1),(64,10**35,10**24,C+1),
    (256,10**26,10**20,10**27),
)


def sources():
    files=("pool.py","feeds.cairo","../commission/entry.py","../commission/entry.rs",
           "../commission/link_driver.py","../commission/stake.py","../contracts/link.py",
           "../../flow/staking_setup.py")
    return {k:cycle.digest(HERE/k) for k in files}


def driver():
    text=(HERE/"../commission/entry.rs").read_text()
    for src,dst in (('["get_epoch_info", "yearly_mint"]','["get_current_epoch", "staker_pool_info"]'),
                    ("feeds::prepare_rewards","feeds::Seed::__wrapper__prepare"),(entry.NAME,NAME),
                    ("context(setup, args,", "context(setup, vec![Arg::Array(args)],"),
                    ("Arg::Array(vec![])","Arg::Array(vec![Arg::Value(7u32.into())])")):
        assert text.count(src)==1,src
        text=text.replace(src,dst)
    return text


def client(tree,exe):
    with tempfile.TemporaryDirectory() as temp:
        source=Path(temp)/"pool.rs"
        source.write_text(driver())
        return entry.link(tree,exe,driver=source,extra=("cairo_lang_runner",))


def run(tree,exe,root):
    stdin="".join(" ".join(map(str,case))+"\n" for case in CASES)
    text=subprocess.check_output([exe,root],cwd=tree,env=cycle.ENV,input=stdin,text=True,timeout=300)
    return json.loads(text)


def encode(text):
    return str(int.from_bytes(text,"big"))


def error():
    message=b"Overflow during computation rewards"
    assert len(message)==35
    return ["1997209042069643135709344952807065910992472029923670688473712229447419591075",
            "1",encode(message[:31]),encode(message[31:]),"4"]


def check(row):
    assert row["entry"]==NAME
    for case,sample in zip(CASES,row["results"],strict=True):
        n,x,y,d=case
        assert sample["input"]==" ".join(map(str,case))
        assert x+n<=M and y*(n+1)<=M
        assert sample["setup"]["Deploy"]==1 and sample["setup"]["StorageWrite"]>=n
        rewards=0
        for i in range(n+1):
            if d==0:
                expected="panic",[encode(b"Division by 0")]
                break
            q=(x+i)*y//d
            if q>M:
                expected="panic",error()
                break
            rewards+=q
            if rewards>M:
                expected="panic",[encode(b"u128_add Overflow")]
                break
        else:
            expected="ok",list(map(str,(0,23,x+n,rewards,173,0,1)))
        assert (sample["status"],sample["output"])==expected,(sample,expected)
        calls=sample["calls"]
        assert set(calls)=={"CallContract","StorageRead"}
        assert calls["CallContract"]==(2 if expected[0]=="ok" else 1)


def configure():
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
        for key in ("calls","setup","output","status","input"):
            assert old[key]==new[key]
        print(old["input"],old["status"],old["steps"],new["steps"],old["builtins"],
              new["builtins"],old["holes"],new["holes"],old["gas"],new["gas"])


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    p=argparse.ArgumentParser()
    p.add_argument("--run",type=Path)
    args=p.parse_args()
    dest=args.run or HERE/"pool.json"
    if args.run:
        if dest.exists():
            raise ValueError("Use a fresh path")
        configure()
        data=entry.measure()
        with dest.open("x") as fp:
            json.dump(data,fp,indent=2,sort_keys=True)
            fp.write("\n")
    review(json.loads(dest.read_text()))
