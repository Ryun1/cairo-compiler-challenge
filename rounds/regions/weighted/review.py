"""Verify the dynamic quotient, caller evidence and retained release receipts."""
# Load this round's translation before the shared commission tooling.
import translation
import fixtures
import ledger
import models
import project
import qualify

from fixtures import HERE
from qualify import paired

B="900df2e9a036807b1b7c88a20866b99939d477c0"


def load(name):
    return paired.loaded(HERE,name)


def main():
    versions,machine,focused,neutral,broader,classes=qualify.check(
        HERE,(ledger.A,B),fixtures.source())
    assert focused==[[103,0],[103,0],[103,0],[12,76]]
    assert neutral=={"different_guard","first_ceil_failure","preserve_ceil","remain_small",
                     "remain_wide","second_ceil_failure"}
    assert broader.pop("commission")==[[1,0]]*4
    assert {name for name,*_ in qualify.verify(load("commission"))}=={"cases::cases::zero_divisor"}
    assert not classes and not any(x for counts in broader.values() for pair in counts for x in pair)
    left,right=[r["vm"] for r in load("one")["samples"][:2]]
    assert all(left[k]["steps"]+left[k]["holes"]>=right[k]["steps"]+right[k]["holes"] for k in left)
    wrapper,production=load("ledger"),load("project")
    qualify.dispatch(HERE,versions,machine,wrapper,production)
    ledger.review(wrapper)
    project.review(production)
    before,after=[wrapper["runs"][a]["results"] for a in "AB"]
    for (name,*_),old,new in zip(ledger.scenarios(),before,after,strict=True):
        if name in ("empty","zero"):
            assert old==new
            continue
        assert new["gas"]<old["gas"] and new["steps"]<old["steps"]
        assert new["steps"]+new["holes"]<old["steps"]+old["holes"]
        assert new["builtins"]["range_check"]<old["builtins"]["range_check"]
        assert new["builtins"]["pedersen"]==old["builtins"]["pedersen"]
    for arm,tools in zip("AB",("control_links","links")):
        info=load("assembled")["compilers"][arm]
        paired.graph(info,versions[arm])
        assert info["driver"]==load(tools)["words"]["driver"]
    assert models.receipt()==load("models")
    assert translation.receipt()==load("proof")
    print("Dynamic quotient regression checks passed.")


if __name__=="__main__":
    main()
