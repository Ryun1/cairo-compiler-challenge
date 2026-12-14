"""Independently compile Portfolio and check its bounded divisions."""
import argparse
import json
from pathlib import Path

from fixtures import HERE
from measure import WORK
import sys
sys.path.insert(0,str(HERE.parent/"linerates"))
from windows import capture,certificate,read

PARAMS=("portfolio","portfolio::portfolio","book")


def receipt(folder=HERE):
    def load(name):
        return json.loads((folder/(name+".json")).read_text())
    trial=load("one")
    bill=load("portfolio")["trials"][1]["samples"][1]["contract"]
    data=read(folder/"portfolio.json.gz",trial["revisions"],trial["machine"],load("links"),
              PARAMS,bill["compiled_hash"],bill["bytecode"])
    return certificate(data)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    p=argparse.ArgumentParser()
    p.add_argument("--export",type=Path)
    p.add_argument("--prove",type=Path)
    args=p.parse_args()
    if args.export:
        capture(WORK/"pricescales",HERE/"portfolio",*PARAMS,args.export)
    if args.prove:
        result=receipt()
        with args.prove.open("x") as f:
            json.dump(result,f,sort_keys=True,indent=2)
            f.write("\n")
    if not args.export and not args.prove:
        assert receipt()==json.loads((HERE/"sites.json").read_text())
