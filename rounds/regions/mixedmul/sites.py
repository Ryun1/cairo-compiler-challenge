"""Independently compile Vault and check its bounded divisions."""
from collections import Counter
import argparse
import json
from pathlib import Path

import vault
from fixtures import HERE,K,R
from measure import WORK
import sys
sys.path.insert(0,str(HERE.parent/"linerates"))
from windows import capture,certificate,read
from dynamic_window import interval

PARAMS=("vault","vault::vault","allocate")


def receipt(folder=HERE):
    def load(name):
        return json.loads((folder/(name+".json")).read_text())
    trial=load("one")
    bill=load("vault")["trials"][1]["samples"][1]["contract"]
    data=read(folder/"vault.json.gz",trial["revisions"],trial["machine"],load("links"),
              PARAMS,bill["compiled_hash"],bill["bytecode"])
    # Require exactly the eight signatures whose inclusive upper
    # endpoints and quotient caps are checked by Mixed.lean.
    u=(K-1)*(R-1)
    pairs=[(R-1,K),(R-1,K)]
    for m,limit in ((1,0),(2,R-2),(1,2*R-2)):
        pairs.extend([(m*u,m*K),(m*u+K*(m*K-1)+limit,R)])
    expected=Counter(((0,n),(d,d),(0,n//d),(0,d-1)) for n,d in pairs)
    actual=Counter(tuple(map(interval,row["types"])) for row in data["rows"])
    if expected!=actual:
        raise ValueError(("Mismatched division plans",expected-actual,actual-expected))
    return certificate(data)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    p=argparse.ArgumentParser()
    p.add_argument("--export",type=Path)
    p.add_argument("--prove",type=Path)
    args=p.parse_args()
    if args.export:
        with vault.project() as project:
            capture(WORK/"mixedmul",project,*PARAMS,args.export)
    if args.prove:
        result=receipt()
        with args.prove.open("x") as f:
            json.dump(result,f,sort_keys=True,indent=2)
            f.write("\n")
    if not args.export and not args.prove:
        assert receipt()==json.loads((HERE/"sites.json").read_text())
