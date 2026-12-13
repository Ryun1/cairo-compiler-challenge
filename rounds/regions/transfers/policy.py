"""Run the full transfer suite under disabled, skipped and grouped policies."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile

import fixtures
from fixtures import HERE
from measure import WORK, ENV, digest, host, parse, revision, verify

POLICIES=["disabled","skip","pair","quad"]


def sources():
    return {k:digest(HERE/k) for k in ("policy.py","policy.rs","../../flow/link.py","../../flow/measure.py")}


def review(data):
    assert data["sources"]==sources()
    assert data["suite"]==hashlib.sha256(fixtures.source().encode()).hexdigest()
    assert sorted(data["trials"])==sorted(POLICIES)
    for policy,results in data["trials"].items():
        diff=verify(results)
        a,b=results["samples"][:2]
        assert len(a["vm"])==130
        if policy in ("disabled","skip"):
            assert not diff and a["statements"]==b["statements"]
        else:
            assert diff
        print(policy,"statements",a["statements"],b["statements"],
              "gas wins and increases",sum(k=="gas" and y<x for _,k,x,y in diff),
              sum(k=="gas" and y>x for _,k,x,y in diff))


def main(out):
    trees={"A":WORK/"payments","B":WORK/"transfers"}
    tools={k:WORK/(t.name+"-policy") for k,t in trees.items()}
    def pins():
        return {k:dict(**revision(t),driver=digest(tools[k])) for k,t in trees.items()}
    data=dict(sources=sources(),revisions=pins(),machine=host(),trials={})
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        file=Path(tmp)/"cases.cairo"
        file.write_text(fixtures.source())
        data["suite"]=digest(file)
        for policy in POLICIES:
            trial=data["trials"][policy]=dict(samples=[])
            for key in "ABBA":
                text=subprocess.check_output([tools[key],policy,file],text=True,cwd=trees[key],env=ENV,timeout=120)
                first=text.splitlines()[0]
                assert first.startswith("statements ")
                sample=dict(arm=key,vm=parse(text,130),statements=int(first.split()[1]))
                trial["samples"].append(sample)
    assert data["revisions"]==pins()
    review(data)
    with Path(out).open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    main(sys.argv[1])
