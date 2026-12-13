"""Verify the compiler pair, stable counters, costs, templates and class interfaces."""
import json

import translate
import bench
import classes
import core
import entries
import signature

BASE = "dbac1baf76208a1f0be083f61570b9215d7bce1a"
CANDIDATE = "bc16facae69897cb00174267595f7438002f4152"


def load(name,repeat=None):
    raw = (bench.HERE/(name+".json")).read_bytes()
    if repeat and raw != (bench.HERE/(repeat+".json")).read_bytes():
        raise ValueError("Unstable repeat "+name)
    data = json.loads(raw)
    expected = BASE if name=="control" else CANDIDATE
    if [data["revisions"][k]["commit"] for k in "AB"] != [BASE,expected]:
        raise ValueError("Wrong compiler pair")
    return data


def scaling(data):
    for case in ["walk","reverse"]:
        for row in data["samples"][:2]:
            def at(n):
                return row["vm"][f"cases::cases::{case}_{n}"]
            for key in ["steps","builtin.range_check_builtin","gas"]:
                step = at(1)[key]-at(0)[key]
                if any(at(n)[key]!=at(0)[key]+n*step for n in (2,64,256,1000)):
                    raise ValueError("Nonlinear costs")
                print(case,row["arm"],key,step)


def main():
    control = load("control")
    cases = load("one","two")
    suite = load("core")
    sig = load("sig-one","sig-two")
    contracts = load("classes")
    for data in (control,suite,sig,contracts):
        if data["machine"]!=cases["machine"]:
            raise ValueError("Different machines")
    if control["application"] or not cases["application"] or bench.verify(control):
        raise ValueError("Invalid control")
    bench.review(control)
    bench.review(cases)
    baseline = control["samples"][0]["vm"]
    if any(cases["samples"][0]["vm"].get(k)!=v for k,v in baseline.items()):
        raise ValueError("Control drift")
    unchanged = ("walk_0","reverse_0","overflow_in_body")
    changed = bench.verify(cases)
    if {n for n,_,_,_ in changed}!={n for n in baseline if not n.endswith(unchanged)}:
        raise ValueError("Unexpected workload changes")
    if [v for v in changed if v[2]<v[3]] != [
            ("cases::cases::accumulator_overflow","gas",6080,6180)]:
        raise ValueError("Unexpected resource increases")
    scaling(cases)
    if suite["revisions"] != cases["revisions"]:
        raise ValueError("Corelib compiler drift")
    core_changes = core.review(suite)
    if len({n for n,_,_,_ in core_changes})!=4 or any(
        y>x and (k!="holes" or y-x>50) for _,k,x,y in core_changes
    ):
        raise ValueError("Unexpected corelib costs")
    print("core changes",core_changes)
    signature.review(sig)
    for mode,count in [("blake2s",12),("sha256",10)]:
        changes = bench.verify(dict(samples=sig[mode]))
        if len({n for n,k,x,y in changes if k=="gas" and y<x})!=count:
            raise ValueError("Signature gas changed")
        if any(y>x and (k!="holes" or y-x>90) for _,k,x,y in changes):
            raise ValueError("Regression outside documented hole counts")
    if contracts["runner"]!=bench.digest(bench.HERE.parent/"global/compile.py"):
        raise ValueError("Class driver changed")
    classes.review(contracts)
    a,b = [row["classes"] for row in contracts["samples"][:2]]
    for name in classes.CASES:
        if name in signature.MODES:
            if b[name]["bytecode"]!=a[name]["bytecode"]-984 or b[name]["sierra"]>=a[name]["sierra"]:
                raise ValueError("Class size drift")
        elif a[name]!=b[name]:
            raise ValueError("Changed control class")
    entry = json.loads((bench.HERE/"entries.json").read_bytes())
    if entry["compiler"]["commit"]!=CANDIDATE or entry["inputs"]!=contracts["inputs"]:
        raise ValueError("Mismatched builtin inspection")
    entries.review(entry)
    for row in cases["samples"]:
        transfer = row["vm"]["cairo_level_tests::erc20_test::test_erc20_transfer"]
        if transfer["builtin.pedersen_builtin"]!=2:
            raise ValueError("Transfer builtin count changed")
    translate.review(load("translation"))


if __name__=="__main__":
    main()
