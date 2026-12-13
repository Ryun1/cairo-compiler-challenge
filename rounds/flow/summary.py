"""Summarize deterministic execution receipts without hiding individual regressions."""
from collections import Counter
import json

from measure import HERE, diff, verify


def aggregate(old, new):
    changes = list(diff(old,new))
    changed = {n for n,_,_,_ in changes}
    mixed = {n for n,_,x,y in changes if x<y}
    totals = []
    for vm in (old,new):
        counter = Counter()
        for value in vm.values():
            counter.update(value)
        totals.append(dict(counter))
    return dict(tests=len(old), gains=len(changed-mixed), unchanged=len(old)-len(changed),
                regressions=sorted(mixed), baseline=totals[0], candidate=totals[1])


def load(name):
    return json.loads((HERE/(name+".json")).read_text())


def run(name_prefix="budget"):
    suite = load("budget-vm" if name_prefix=="budget" else name_prefix)
    verify(suite)
    a,b = [s["vm"] for s in suite["samples"][:2]]
    result = {}
    for name,kind in [("upstream",False),("payments",True)]:
        group = [{k:v for k,v in vm.items() if ("::payments::" in k)==kind} for vm in (a,b)]
        result[name] = aggregate(*group)
        if result[name]["tests"]!=(5 if kind else 87):
            raise ValueError("Incorrect program grouping")
        if name=="upstream":
            other = load(name_prefix+"-cumulative")
            verify(other)
            for left,right in zip(suite["samples"],other["samples"]):
                if left["arm"]!=right["arm"] or any(left["vm"][k]!=right["vm"][k] for k in group[0]):
                    raise ValueError("Upstream suite did not repeat")
    return result


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
