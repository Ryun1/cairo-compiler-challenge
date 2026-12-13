"""Verify the retained compiler pairs, workload coverage, resource changes and Lean proofs."""
import json

import bench
import classes
import core
import signature
import translate

BASE = "de542b264538ae2996a6a6c55018236f67d5374c"
CANDIDATE = "3032f7e9ba1f60f2d5596ffef5c202aac249a392"


def load(name, repeat=None):
    raw = (bench.HERE/(name+".json")).read_bytes()
    if repeat and raw != (bench.HERE/(repeat+".json")).read_bytes():
        raise ValueError(f"Unstable repeat {name}")
    data = json.loads(raw)
    expected = BASE if name == "control" else CANDIDATE
    if [data["revisions"][arm]["commit"] for arm in "AB"] != [BASE, expected]:
        raise ValueError("Wrong compiler pair")
    return data


def main():
    control = load("control")
    cases = load("one","two")
    suite = load("core")
    sig = load("sig","sig-repeat")
    contracts = load("classes")
    for data in [control,suite,sig,contracts]:
        if data["machine"] != cases["machine"]:
            raise ValueError("Different machines")
    if control["application"] or not cases["application"] or bench.verify(control):
        raise ValueError("Invalid control")
    bench.review(control)
    bench.review(cases)
    baseline = control["samples"][0]["vm"]
    if any(cases["samples"][0]["vm"].get(k)!=v for k,v in baseline.items()):
        raise ValueError("Control drift")
    changed = bench.verify(cases)
    if {n for n,_,_,_ in changed} != {n for n in baseline if not n.endswith("::wide_branch")}:
        raise ValueError("Unexpected workload changes")
    if suite["revisions"] != cases["revisions"] or core.review(suite):
        raise ValueError("Corelib drift")
    signature.review(sig)
    for mode,count in [("blake2s",9),("sha256",7)]:
        rows = bench.verify(dict(samples=sig[mode]))
        if len({r[0] for r in rows}) != count:
            raise ValueError("Unexpected signature changes")
        changed.extend(rows)
    if any(x<y for _,_,x,y in changed):
        raise ValueError("Resource increase")
    if contracts["runner"] != bench.digest(bench.HERE/"compile.py"):
        raise ValueError("Class driver drift")
    classes.review(contracts)
    translate.review(load("translation"))


if __name__=="__main__":
    main()
