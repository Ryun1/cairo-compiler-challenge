"""Check coverage, identity, repeatability, branch costs and emitted constraints."""
import json

import partition
import validate
import classes
import consumer
import core
import signature

BASE = ("bc16facae69897cb00174267595f7438002f4152","c9d9ea4392b15613a5655b183aa3bc6bed9d30e0")
CANDIDATE = ("e6c426dc51cb7c839504e2e4d61fe9b129c74861","ef66a755bb5722893736e5987ef4b0c3cdf8da3e")


def load(name,repeat=None):
    raw = (partition.HERE/(name+".json")).read_bytes()
    if repeat and raw != (partition.HERE/(repeat+".json")).read_bytes():
        raise ValueError("Unstable repeat "+name)
    data = json.loads(raw)
    for arm in "AB":
        pin = data["revisions"][arm]
        expected = BASE if arm=="A" or name in ("control","staking-control") else CANDIDATE
        if (pin["commit"],pin["tree"])!=expected:
            raise ValueError("Unrecognized compiler")
    return data


def lower(changes,expected):
    if any(x<=y for _,_,x,y in changes):
        raise ValueError("Resource increase")
    gases = {n for n,key,_,_ in changes if key=="gas"}
    if len(gases)!=expected or gases!={n for n,_,_,_ in changes}:
        raise ValueError("Unexpected changed tests")
    return gases


def main():
    control = load("control")
    cases = load("one","two")
    suite = load("core")
    sig = load("sig-one","sig-two")
    contracts = load("classes")
    for data in (control,suite,sig,contracts):
        if data["machine"]!=cases["machine"]:
            raise ValueError("Different machines")
    if control["application"] or not cases["application"] or partition.verify(control):
        raise ValueError("Invalid control")
    partition.review(control)
    partition.review(cases)
    if control["revisions"]["A"]!=control["revisions"]["B"] or (
            cases["revisions"]["A"]!=control["revisions"]["A"]):
        raise ValueError("Control compiler changed")
    baseline = control["samples"][0]["vm"]
    if any(cases["samples"][0]["vm"].get(k)!=v for k,v in baseline.items()):
        raise ValueError("Control drift")
    if lower(partition.verify(cases),13)!=set(baseline):
        raise ValueError("Changed application test")
    if suite["revisions"]!=cases["revisions"]:
        raise ValueError("Corelib compiler drift")
    changed = core.review(suite)
    lower(changed,4)
    print("core",changed)
    signature.review(sig)
    for mode,count in (("blake2s",11),("sha256",9)):
        lower(partition.verify(dict(samples=sig[mode])),count)
    if contracts["runner"]!=partition.digest(partition.HERE.parent/"global/compile.py"):
        raise ValueError("Class driver changed")
    classes.review(contracts)
    a,b = [row["classes"] for row in contracts["samples"][:2]]
    for name in classes.CASES:
        if name in signature.MODES:
            if (b[name]["bytecode"]>=a[name]["bytecode"] or b[name]["sierra"]>=a[name]["sierra"]
                    or b[name]["compiled_hash"]==a[name]["compiled_hash"]):
                raise ValueError("Class comparison changed")
        elif a[name]!=b[name]:
            raise ValueError("Changed control class")
    validate.review(load("translation"))
    series = [load("staking-"+name) for name in ("control","one","two")]
    consumer.review(series)
    if series[0]["machine"]!=cases["machine"]:
        raise ValueError("Different staking machine")


if __name__=="__main__":
    main()
