"""Rerun all generated arithmetic on the selected compiler against the prior receipt."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import tempfile

from limb_stress import source, review as review_control
from measure import HERE, WORK, ENV, digest, diff, host, parse, revision
from summarize import record


def review(data):
    control = json.loads((HERE/"limb-stress.json").read_text())
    review_control(control)
    if (data["control"]!=digest(HERE/"limb-stress.json") or data["runner"]!=digest(Path(__file__)) or
            data["machine"]!=control["machine"] or data["seeds"]!=control["seeds"] or
            data["stats"]!=control["stats"] or data["changed"]!=0):
        raise ValueError("Different arithmetic or counters")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("raw",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--candidate",required=True)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh path")
    path = HERE/"limb-stress.json"
    control = json.loads(path.read_text())
    review_control(control)
    if digest(args.raw)!=control["sha256"]:
        raise ValueError("Unexpected input")
    tree = WORK/args.candidate
    tool = tree/"target/release/cairo-test"
    def pin():
        return dict(**revision(tree),binary=digest(tool))
    data = dict(machine=host(),compiler=pin(),control=digest(path),runner=digest(Path(__file__)),
                seeds=0,stats=Counter(),changed=0)
    with tempfile.TemporaryDirectory(dir=WORK) as tmp, args.raw.open() as raw:
        f = Path(tmp)/"limbs.cairo"
        for seed,line in enumerate(raw):
            reference = json.loads(line)
            f.write_text(source(seed))
            if reference["seed"]!=seed or reference["source"]!=digest(f):
                raise ValueError("Mismatched program")
            text = subprocess.check_output([tool,"--print-resource-usage","-s",f],
                        text=True,cwd=tree,env=ENV,timeout=180)
            vm = parse(text,12)
            data["changed"] += int(vm!=reference["vm"]["B"])
            record(data["stats"],diff(reference["vm"]["A"],vm))
            data["seeds"] += 1
            if seed%32==0:
                print(seed,flush=True)
    if pin()!=data["compiler"]:
        raise ValueError("Changed build")
    with args.output.open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")
    review(data)
    print(data["stats"])


if __name__=="__main__":
    main()
