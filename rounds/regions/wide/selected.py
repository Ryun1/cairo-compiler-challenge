"""Compare the retained order contract using the closed-prefix compiler."""
from contract import ROOT, inputs, review
from measure import ENV, WORK, digest, host, parse, revision
import json
from pathlib import Path
import subprocess
import sys


def main(path):
    trees=dict(A=WORK/"regions", B=WORK/"prefixregions")
    def pins():
        return {a:dict(**revision(t),driver=digest(WORK/(t.name+"-classes")),
                       binary=digest(t/"target/release/cairo-test")) for a,t in trees.items()}
    data=dict(machine=host(),revisions=pins(),sources=inputs(),trials=[],runner=digest(Path(__file__)))
    for second in ("A","B","B"):
        trial=dict(second=second,samples=[])
        for arm in "ABBA":
            t=trees[second if arm=="B" else "A"]
            def run(cmd):
                return subprocess.check_output(cmd,cwd=t,env=ENV,text=True,timeout=180)
            contract=json.loads(run([WORK/(t.name+"-classes"),"orders",ROOT]))
            counters=parse(run([t/"target/release/cairo-test","--print-resource-usage","--starknet",ROOT]),4)
            trial["samples"].append(dict(arm=arm,contract=contract,vm=counters))
        data["trials"].append(trial)
    assert pins()==data["revisions"]
    review(data)
    with path.open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write("\n")


if __name__=="__main__":
    main(Path(sys.argv[1]))
