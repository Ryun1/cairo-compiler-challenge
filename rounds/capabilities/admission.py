"""Compile each contract twice per compiler and mode, checking the actual class."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "flow"))
from measure import WORK, ENV, digest, host, revision

TREES = dict(A=WORK/"partition", B=WORK/"capabilities")
TOOLS = {arm:t/"target/release/starknet-compile" for arm,t in TREES.items()}
AUDIT = TREES["A"]/"crates/cairo-lang-starknet-classes/src/allowed_libfuncs_lists/audited.json"
SPLIT, ADD, SUB, MUL, DIV = ["bounded_int_"+op for op in ("constrain","add","sub","mul","div_rem")]
OPTIONAL = [SPLIT, ADD, SUB, MUL, DIV]
CASES = {
    "policy": {**{op:[op] for op in OPTIONAL},
               "legacy":OPTIONAL, "future":[MUL], "deprecated":[DIV]},
    "single": {"one":["downcast"], "none":["downcast",SPLIT], "no_widen":["upcast"]},
    "plain": {"no_hash":["pedersen","hades_permutation"]},
    "fixed": {"no_hash":["pedersen","hades_permutation"]},
    "map": {"no_hash":["pedersen","hades_permutation"]},
}


def pins():
    return {k:dict(**revision(t),tool=digest(TOOLS[k])) for k,t in TREES.items()}


def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()


def build(arm, name, mode, label, denied, tmp):
    cmd = [TOOLS[arm], "-s", "-r", HERE/(name+".cairo")]
    if mode == "compact":
        cmd.append("--optimize-class-size")
    if denied:
        policy = json.loads(AUDIT.read_text())["allowed_libfuncs"]
        for op in denied:
            if label=="future":
                policy[op] = {"stable":{"major":1,"minor":11}}
            elif label=="deprecated":
                policy[op] = {"deprecated":{"major":1,"minor":10}}
            else:
                del policy[op]
        tmp.write_text(json.dumps({"allowed_libfuncs":sorted(policy) if label=="legacy" else policy}))
        cmd.extend(["--allowed-libfuncs-list-file",tmp])
    p = subprocess.run(cmd,cwd=TREES[arm],env=ENV,capture_output=True,text=True,timeout=120)
    if p.returncode:
        reason = re.match(r'Error: Libfunc (\w+) (is not allowed|requires version|is deprecated)',p.stderr)
        if p.returncode != 1 or not reason or reason[1] not in denied:
            raise RuntimeError(p.stderr)
        return {"rejected":reason[1],"reason":reason[2]}
    obj = json.loads(p.stdout)
    ids = sorted({n.split("<")[0] for _,n in obj["sierra_program_debug_info"]["libfunc_names"]})
    if set(ids).intersection(denied):
        raise ValueError("Emitted restricted operation")
    selectors = {k:[e["selector"] for e in es] for k,es in obj["entry_points_by_type"].items()}
    return dict(abi=fingerprint(obj["abi"]),selectors=selectors,words=len(obj["sierra_program"]),
                sha256=hashlib.sha256(p.stdout.encode()).hexdigest(),ops=ids)


def review(data):
    passed = 0
    for mode in ("normal","compact"):
        for name,cases in CASES.items():
            rows = data[mode][name]
            if [s["arm"] for s in rows]!=list("ABBA"):
                raise ValueError("Order")
            assert rows[0]==rows[3] and rows[1]==rows[2]
            a,b = [s["cases"] for s in rows[:2]]
            assert a["default"]==b["default"] and "sha256" in a["default"]
            assert a.keys()==b.keys()==set(cases)|{"default"}
            for label,denied in cases.items():
                x,y = a[label],b[label]
                for i in (x,y):
                    if "rejected" in i:
                        assert i["rejected"] in denied
                    else:
                        assert not set(denied).intersection(i["ops"])
                        for k in ("abi","selectors"):
                            assert i[k]==a["default"][k]
                if name=="fixed":
                    assert x==a["default"] and y["rejected"]=="pedersen"
                elif name=="map":
                    assert x==y and y["rejected"]=="pedersen"
                elif name=="plain":
                    assert x==y==a["default"]
                else:
                    assert "rejected" in x and "sha256" in y,(name,label,x,y)
                    if label==SPLIT:
                        assert "downcast" in y["ops"] and ADD in y["ops"]
                    if label=="one":
                        assert SPLIT in y["ops"]
                    if label=="none":
                        assert ADD not in y["ops"]
                    passed+=1
    print(passed,"newly accepted arithmetic cases across two modes")


def main(out):
    if out.exists():
        raise ValueError("Use fresh path")
    data = dict(revisions=pins(),machine=host(),audited=digest(AUDIT),driver=digest(Path(__file__)),
                inputs={n:digest(HERE/(n+".cairo")) for n in CASES})
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        tmp = Path(folder)/"allow.json"
        for mode in ("normal","compact"):
            data[mode]={}
            for name,cases in CASES.items():
                rows = []
                for arm in "ABBA":
                    results = {k:build(arm,name,mode,k,v,tmp) for k,v in {"default":[],**cases}.items()}
                    rows.append(dict(arm=arm,cases=results))
                data[mode][name]=rows
                print(mode,name,flush=True)
    assert data["revisions"]==pins()
    with out.open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write("\n")
    review(data)


if __name__=="__main__":
    main(Path(sys.argv[1]))
