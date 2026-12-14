"""Qualify full-width digit fusion across caller, class, runner and arithmetic claims."""
import fixtures
import models
import pool
import project_check
import sites
import qualify
from fixtures import HERE
from measure import verify


def load(name):
    return qualify.paired.loaded(HERE,name)


def broad(versions,machine):
    other={}
    for name,origin in (("weighted","weighted"),("limbs","limbprices"),("inline","linerates")):
        data=load(name)
        assert data["machine"]==machine and data["revisions"]==versions
        assert data["source"]==load(f"../{origin}/one")["source"]
        other[name]=qualify.summary(verify(data))
        print(name,other[name])
    return other


def main():
    versions,machine,changed,neutral,broader,classes=qualify.check(HERE,(pool.A,pool.B),fixtures.source())
    broader.update(broad(versions,machine))
    assert changed==[[112,0],[112,0],[112,0],[1,90]]
    assert neutral=={"ceiling","edge_2","edge_3","order","shared_product",
                     "shared_quotient","valid_2","valid_3"}
    assert not classes
    assert broader.pop("commission")==[[18,0],[18,0],[17,0],[1,16]]
    assert broader.pop("weighted")==[[1,1],[2,1],[1,1],[1,2]]
    assert broader.pop("inline")==[[1,0],[1,0],[1,0],[0,1]]
    assert all(not any(x for pair in value for x in pair) for value in broader.values())
    previous,next_=[s["vm"] for s in load("weighted")["samples"][:2]]
    # Preserve the adverse result for a pair of widened u64s.
    [key]=[k for k in previous if next_[k]["steps"]>previous[k]["steps"]]
    assert key.endswith("::remain_small")
    assert [previous[key]["gas"],next_[key]["gas"]]==[4180,9560]
    wrapper,production=load("pool"),load("project")
    qualify.dispatch(HERE,versions,machine,wrapper,production)
    pool.review(wrapper)
    project_check.review(production)
    assert len(wrapper["runs"]["B"]["results"])==17
    assert len(production["runs"]["B"]["samples"])==103
    for dataset,key in ((wrapper,"results"),(production,"samples")):
        old,new=[dataset["runs"][k][key] for k in "AB"]
        for x,y in zip(old,new,strict=True):
            if key=="samples" and not x["function"].endswith("compute_rewards_rounded_down"):
                assert x==y
                continue
            assert x["gas"]>y["gas"] and x["steps"]>y["steps"]
            assert x["steps"]+x["holes"]>y["steps"]+y["holes"]
            assert x["builtins"]["range_check"]>y["builtins"].get("range_check",0)
            assert x["builtins"].get("pedersen")==y["builtins"].get("pedersen")
    assert models.receipt()==load("models")
    slots=load("sites")
    assert sites.receipt()==slots
    assert len(slots["sites"])==8 and slots["mutations"]==3258 and slots["kernel_rejected"]==12
    print("Full-width checks passed.")


if __name__=="__main__":
    main()
