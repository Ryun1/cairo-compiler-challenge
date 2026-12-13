"""Check deterministic series, scaling, controls, ABI and machine-checked semantics."""
import json
import subprocess

import bench
import classes
import core
import signature
import sizes
import translate

BASE = "3032f7e9ba1f60f2d5596ffef5c202aac249a392"
CANDIDATE = "0d0d2535967b47126928469f66a52ace4ea91502"


def load(name, repeat=None):
    raw = (bench.HERE/(name+".json")).read_bytes()
    if repeat and raw != (bench.HERE/(repeat+".json")).read_bytes():
        raise ValueError("Unstable repeat "+name)
    data = json.loads(raw)
    expected = BASE if name=="control" else CANDIDATE
    if [data["revisions"][k]["commit"] for k in "AB"]!=[BASE,expected]:
        raise ValueError("Wrong compiler pair")
    return data


def scaling(data):
    for case in ["body","recur"]:
        for row in data["samples"][:2]:
            seq = [0,1,2,64,256]
            def at(n):
                return row["vm"]["cases::cases::"+case+"_"+str(n)]
            for key in ["steps","builtin.range_check_builtin","gas"]:
                step = at(1)[key]-at(0)[key]
                if any(at(n)[key]!=at(0)[key]+n*step for n in seq):
                    raise ValueError("Nonlinear costs")
                print(case,row["arm"],key,step)


def main():
    control = load("control")
    cases = load("one","two")
    suite = load("core")
    sig = load("sig-one","sig-two")
    contracts = load("classes")
    variants = load("sizes")
    for data in [control,suite,sig,contracts,variants]:
        if data["machine"]!=cases["machine"]:
            raise ValueError("Different machines")
    if control["application"] or not cases["application"] or bench.verify(control):
        raise ValueError("Invalid control")
    bench.review(control)
    bench.review(cases)
    baseline = control["samples"][0]["vm"]
    if any(cases["samples"][0]["vm"].get(k)!=v for k,v in baseline.items()):
        raise ValueError("Control drift")
    unchanged = ("full_width_call","preserves_wide","changes_type","body_0","recur_0")
    changed = bench.verify(cases)
    if {n for n,_,_,_ in changed}!={n for n in baseline if not n.endswith(unchanged)}:
        raise ValueError("Unexpected workload changes")
    if any(x<y for _,_,x,y in changed):
        raise ValueError("Resource increase")
    scaling(cases)
    if suite["revisions"]!=cases["revisions"] or core.review(suite):
        raise ValueError("Corelib drift")
    signature.review(sig)
    if any(bench.verify(dict(samples=sig[m])) for m in signature.MODES):
        raise ValueError("Signature differences")
    if contracts["runner"]!=bench.digest(bench.HERE.parent/"global/compile.py"):
        raise ValueError("Class driver changed")
    classes.review(contracts)
    if contracts["samples"][0]["classes"]!=contracts["samples"][1]["classes"]:
        raise ValueError("Changed application class")
    if variants["revisions"]!=contracts["revisions"]:
        raise ValueError("Different class tools")
    sizes.review(variants)
    out = subprocess.check_output(["lean","-DwarningAsError=true",bench.HERE/"Parameters.lean"],text=True)
    if "sorryAx" in out or any("'Parameters."+n+"'" not in out for n in ("roundtrip","all_calls","accumulator")):
        raise ValueError("Missing theorem")
    print(out)
    translate.review(load("translation"))


if __name__=="__main__":
    main()
