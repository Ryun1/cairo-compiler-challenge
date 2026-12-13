"""Release public-client counters from immutable trees and a target-controlled cfg."""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import cases

HERE = cases.HERE
sys.path.insert(0, str(HERE.parent/"flow"))
import measure
import core
sys.path.insert(0, str(HERE.parent/"language"))
import examples

WORK = measure.WORK
BEFORE = WORK/"spectrum"
AFTER = WORK/"elisionrun"/"equal"
DRIVER = AFTER.parent/"eq-tests"/"driver"
ENV = {k:v for k,v in measure.ENV.items() if k != "CARGO_MANIFEST_DIR"}
POLICY = dict(control="single", paired="eight", disabled="restricted", identity="single")


def invoke(tree,policy,mode,path):
    return subprocess.check_output([DRIVER,policy,mode,path],cwd=tree,env=ENV,text=True,timeout=480)


def pins(after=AFTER):
    return dict(base=measure.revision(BEFORE),candidate=measure.revision(after),
                tool=measure.digest(DRIVER),source=measure.digest(HERE/"driver.rs"))


def data_source(suite):
    return {"abi":cases.contract,"typed":cases.source,"language":examples.source}[suite]()


def run(suite,mode,after=AFTER):
    result=dict(suite=suite,mode=mode,machine=measure.host(),pins=pins(after),samples=[])
    with tempfile.TemporaryDirectory(dir=WORK) as temp:
        if suite=="core":
            jobs=[("test","corelib",738)]
        else:
            source=data_source(suite)
            path=Path(temp)/("contract.cairo" if suite=="abi" else "cases.cairo")
            path.write_text(source)
            result["source"]=measure.digest(path)
            jobs=[("starknet" if suite=="abi" else "test",path,source.count("#[test]"))]
            if suite=="language":
                jobs.append(("starknet",measure.PROJECT,87))
        for arm in "ABBA":
            tree=BEFORE if arm=="A" or mode=="identity" else after
            policy="single" if arm=="A" else POLICY[mode]
            vm={}
            sizes=[]
            for cmd,path,n in jobs:
                raw=invoke(tree,policy,cmd,path)
                sizes.append(int(re.match(r"statements (\d+)\n",raw)[1]))
                vm.update(core.counters(raw) if suite=="core" else measure.parse(raw,n))
            print(arm,policy,sizes,len(vm),flush=True)
            result["samples"].append(dict(arm=arm,vm=vm,sizes=sizes))
    assert result["pins"]==pins(after)
    changes=measure.verify(result)
    if mode!="paired":
        assert not changes
        assert result["samples"][0]["sizes"]==result["samples"][1]["sizes"]
    print(len(changes),"counter changes")
    return result


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    parser=argparse.ArgumentParser()
    parser.add_argument("suite",choices=["typed","abi","language","core"])
    parser.add_argument("mode",choices=list(POLICY))
    parser.add_argument("output",type=Path)
    parser.add_argument("--pairs",action="store_true")
    args=parser.parse_args()
    if args.output.exists():
        raise ValueError("Choose a new output path")
    record=run(args.suite,args.mode,AFTER.parent/"eq-pairs" if args.pairs else AFTER)
    with args.output.open("x") as out:
        json.dump(record,out,sort_keys=True,indent=2)
        out.write("\n")
