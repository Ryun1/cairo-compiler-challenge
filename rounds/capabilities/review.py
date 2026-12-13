"""Replay the decision proofs and check identities, defaults, and fallback receipts."""
import json

import admission
import execution
import storage
import translation
import classes
import partition
import signature
from admission import HERE, digest
from measure import verify

A = ("e6c426dc51cb7c839504e2e4d61fe9b129c74861","ef66a755bb5722893736e5987ef4b0c3cdf8da3e")
B = ("72046497258d0767c988aa2a0e360807827fad78","d0fc2d56a5f706a086ae375fc795ccccdf2be442")


def load(name):
    data=json.loads((HERE/(name+".json")).read_text())
    for key,pin in data.get("revisions",{"B":data.get("pins")}).items():
        assert (pin["commit"],pin["tree"])=={"A":A,"B":B}[key]
    return data


def main():
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    adm=load("admission")
    assert adm["driver"]==digest(HERE/"admission.py")
    assert adm["inputs"]=={name:digest(HERE/(name+".cairo")) for name in admission.CASES}
    admission.review(adm)
    vm=load("default")
    assert vm["application"] and not verify(vm) and len(vm["samples"][0]["vm"])==100
    partition.review(vm)
    erc=load("storage")
    assert erc["revisions"]==vm["revisions"]
    storage.review(erc)
    sig=load("sig")
    signature.review(sig)
    for mode in signature.MODES:
        assert not verify(dict(samples=sig[mode]))
        assert sig[mode][0]["statements"]==sig[mode][1]["statements"]
    contracts=load("classes")
    assert contracts["runner"]==digest(HERE.parent/"global/compile.py")
    classes.review(contracts)
    assert contracts["samples"][0]["classes"]==contracts["samples"][1]["classes"]
    proof=load("translation")
    assert proof["pins"]["inputs"]==translation.inputs()
    assert translation.check(proof["cases"])==proof["proof"]
    costs=load("execution")
    assert costs["pins"]["driver"]==digest(HERE/"driver.rs")
    assert costs["pins"]["runner"]==digest(HERE/"execution.py")
    execution.review(costs)
    for run in (vm,erc,sig,contracts,costs):
        assert run["machine"]==adm["machine"]
    print("Verified target choices, emitted branch proofs, controls and default behavior.")


if __name__=="__main__":
    main()
