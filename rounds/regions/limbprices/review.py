"""Review the release pairs, all deployed classes, arithmetic and changed instructions."""
import codecheck
import fixtures
import models
import project_check
import yearly
import qualify
from fixtures import HERE
from measure import digest,verify
import signature


def load(name):
    return qualify.paired.loaded(HERE,name)


def signatures(versions,machine):
    links=load("signature_links")
    data=load("signatures")
    assert data["machine"]==machine
    assert links["source"]==digest(HERE/"../../flow/signature.rs")
    assert links["linker"]==digest(HERE/"../contracts/link.py")
    signature.review(data)
    for key,n in (("blake2s",11),("sha256",9)):
        assert qualify.summary(verify({"samples":data[key]}))==[[n,0],[n,0],[n,0],[0,n]]
    for arm,name in zip("AB",("control_links","links")):
        info=links["graphs"][arm]
        qualify.paired.graph(info,versions[arm])
        assert info["libs"]==load(name)["words"]["libs"]
        assert info["driver"]==data["revisions"][arm]["driver"]
        qualify.paired.graph(data["revisions"][arm],versions[arm])


def main():
    pins=(yearly.A,yearly.B)
    versions,machine,focused,neutral,broader,classes=qualify.check(HERE,pins,fixtures.source())
    assert focused==[[127,0],[127,0],[127,0],[2,68]]
    cases={f"{kind}_{case}_{profile}" for kind in ("checked","full")
           for case in ("wrap","over") for profile,_ in fixtures.vectors(*fixtures.CASES[case])}
    assert neutral==cases|{"adverse_widths","mixed_join","not_a_widening"}
    assert classes=={"sha256","blake2s"}
    for key in ("one","commission","weighted"):
        data=load(key)
        assert data["revisions"]==versions and data["machine"]==machine
        if key=="weighted":
            assert data["source"]==load("../weighted/one")["source"]
            assert qualify.summary(verify(data))==[[3,0],[3,0],[3,0],[0,3]]
        left,right=[r["vm"] for r in data["samples"][:2]]
        assert all(left[k]["steps"]+left[k]["holes"]>=right[k]["steps"]+right[k]["holes"] for k in left)
    assert broader["core"]==[[4,0],[4,0],[4,0],[0,4]]
    assert broader.pop("commission")==[[19,0],[19,0],[19,0],[0,11]]
    assert all(not any(x for pair in broader[key] for x in pair)
               for key in ("wordprices","language"))
    signatures(versions,machine)
    wrapper,production=load("yearly"),load("project")
    qualify.dispatch(HERE,versions,machine,wrapper,production)
    yearly.review(wrapper)
    project_check.review(production)
    before,after=[wrapper["runs"][a]["results"] for a in "AB"]
    for old,new in zip(before,after,strict=True):
        assert new["gas"]<old["gas"] and new["steps"]<old["steps"]
        assert new["steps"]+new["holes"]<old["steps"]+old["holes"]
        assert new["builtins"]["range_check"]<old["builtins"]["range_check"]
    for arm,tools in zip("AB",("control_links","links")):
        info=load("assembled")["compilers"][arm]
        qualify.paired.graph(info,versions[arm])
        assert info["driver"]==load(tools)["words"]["driver"]
    assert models.receipt()==load("models")
    assert codecheck.receipt()==load("proof")
    print("Limb product checks passed.")


if __name__=="__main__":
    main()
