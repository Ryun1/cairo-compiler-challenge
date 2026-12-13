"""Run the full indexed suite under disabled, skipped and grouped policies."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys
import tempfile

import fixtures
from fixtures import HERE
from measure import WORK, ENV, digest, host, parse, revision, verify

POLICIES=["disabled","skip","pair","quad"]


def sources():
    return {k:digest(HERE/k) for k in ("policy.py","../transfers/policy.rs","../../flow/link.py","../../flow/measure.py")}


def reduced():
    return re.sub(r"#\[test\]\n(?:#\[should_panic[^\n]*\n)?fn \w+_256\(\)[^\n]+","",fixtures.source())


def review(data):
    assert data["sources"]==sources()
    assert data["suite"]==hashlib.sha256(fixtures.source().encode()).hexdigest()
    assert data["reduced"]==hashlib.sha256(reduced().encode()).hexdigest()
    assert sorted(data["trials"])==sorted(POLICIES)
    assert set(data["limits"]) <= set(POLICIES)
    for policy,results in data["trials"].items():
        diff=verify(results)
        a,b=results["samples"][:2]
        if policy in data["limits"]:
            assert len(a["vm"])==63
            rows=data["limits"][policy]
            assert "".join(x["arm"] for x in rows)=="ABBA"
            assert all(x["error"]=="Offset overflow" for x in rows)
        else:
            assert len(a["vm"])==70
        if policy in ("disabled","skip"):
            assert not diff and a["statements"]==b["statements"]
        print(policy,"statements",a["statements"],b["statements"],
              "gas wins and increases",sum(k=="gas" and y<x for _,k,x,y in diff),
              sum(k=="gas" and y>x for _,k,x,y in diff))


def main(out):
    trees={"A":WORK/"signedtotals","B":WORK/"multitotal"}
    tools={k:WORK/(t.name+"-policy") for k,t in trees.items()}
    def pins():
        return {k:dict(**revision(t),driver=digest(tools[k])) for k,t in trees.items()}
    data=dict(sources=sources(),revisions=pins(),machine=host(),trials={},limits={})
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        file=Path(tmp)/"cases.cairo"
        file.write_text(fixtures.source())
        data["suite"]=digest(file)
        partial=Path(tmp)/"short.cairo"
        partial.write_text(reduced())
        data["reduced"]=digest(partial)
        for policy in POLICIES:
            trial=data["trials"][policy]=dict(samples=[])
            for key in "ABBA":
                def run(path):
                    return subprocess.run([tools[key],policy,path],text=True,cwd=trees[key],
                        env=ENV,timeout=180,capture_output=True)
                full=run(file)
                case=full
                count=70
                if full.returncode:
                    # The unmodified disabled policy overflows an AP offset
                    # for some large inlined inputs. Require the same failure
                    # class on all four arms before comparing shorter calls.
                    match=re.search(r"Got 'Offset overflow' error",full.stderr)
                    if not match:
                        raise ValueError(full.stderr[:900])
                    data["limits"].setdefault(policy,[]).append(
                        dict(arm=key,error="Offset overflow",status=full.returncode))
                    case=run(partial)
                    count=63
                    if case.returncode:
                        raise ValueError(case.stderr[:900])
                text=case.stdout
                first=text.splitlines()[0]
                assert first.startswith("statements ")
                sample=dict(arm=key,vm=parse(text,count),statements=int(first.split()[1]))
                trial["samples"].append(sample)
                print(policy,key,count,flush=True)
    assert data["revisions"]==pins()
    review(data)
    with Path(out).open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    main(sys.argv[1])
