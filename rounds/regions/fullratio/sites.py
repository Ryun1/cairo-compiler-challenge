"""Recompile the pinned Pool class and check bounded divisions reachable from get_pool_member_info_v1."""
import argparse
import json
from pathlib import Path
import sys

from fixtures import HERE,K,R,M
from pool import POOL,TREES,staking_setup
sys.path.insert(0,str(HERE.parent/"linerates"))
from windows import capture,certificate,read
from dynamic_window import interval

PARAMS=("staking",POOL,"get_pool_member_info_v1")


def receipt(folder=HERE):
    def load(name):
        return json.loads((folder/(name+".json")).read_text())
    trial=load("one")
    body=load("project")["runs"]["B"]["classes"][POOL]
    data=read(folder/"pool.json.gz",trial["revisions"],trial["machine"],load("links"),
              PARAMS,body["hash"],body["words"])
    proof=certificate(data)
    # Bind the six reachable Sierra division signatures to Digits.endpoints.
    active=[(site,row) for site,row in zip(proof["sites"],data["rows"],strict=True)
            if site["reachable"]]
    assert len({site["function"] for site,_ in active})==1
    bounds=((M,K,K),((K-1)*M,K,K),(M,0,K-1),(R-K-1,0,K-1),
            (K*R-2*K,K,M),(K*R-K-1,K,M))
    for i,((site,row),(top,lo,hi)) in enumerate(zip(active,bounds,strict=True)):
        types=[(0,top),(lo,hi),(0,top//max(lo,1)),(0,hi-1)]
        assert list(map(interval,row["types"]))==types
        assert site["pc"]==row["pc"] and site["end"]==row["end"]
        assert row["refs"][2]==(str(K) if i<2 else "[fp + -3]")
        assert row["ap"]==(4,4,5,5,7,7)[i]
    assert active[0][1]["refs"][1]=="[fp + -5]"
    return proof


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    p=argparse.ArgumentParser()
    p.add_argument("--export",type=Path)
    p.add_argument("--prove",type=Path)
    args=p.parse_args()
    if args.export:
        staking_setup.verify()
        capture(TREES["B"],staking_setup.ROOT,*PARAMS,args.export)
        staking_setup.verify()
    if args.prove:
        result=receipt()
        with args.prove.open("x") as f:
            json.dump(result,f,sort_keys=True,indent=2)
            f.write("\n")
    if not args.export and not args.prove:
        assert receipt()==json.loads((HERE/"sites.json").read_text())
