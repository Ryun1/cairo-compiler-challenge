"""Verify the second direct lane and compare all pilot deltas against baseline."""
from measure_pairs import AFTER,HERE,core,measure
import emit
import replay_equal

B="76806da4681daffdd683a4eb22f39b6b0b178c0b"


def verify(load,validate,stats,rebuild):
    sizes=load("pairs/sizes")
    pins=sizes["pins"]
    assert pins["candidate"]["commit"]==B
    ref=load("sizes")["pins"]
    assert all(pins[k]==ref[k] for k in ("source","base","tool"))
    emit.validate(sizes,HERE/"pairs")
    if rebuild:
        assert sizes==emit.generate(False,HERE/"pairs",AFTER.parent/"eq-pairs")
    rc="builtin.range_check_builtin"
    suites={}
    for suite,steps,gas,checks,holes in (
        ("typed",(174,0),(174,0),(158,0),None),
        ("abi",(78,0),(78,0),(60,0),(0,23)),
        ("language",(29,2),(29,2),(26,0),(2,0)),
        ("core",(66,17),(66,17),(58,0),(39,0)),
    ):
        result=load(f"pairs/{suite}-one")
        baseline=result["samples"][0]
        assert baseline==load(suite+"-one")["samples"][0]
        changes=validate(suite,result,pins,"paired")
        suites[suite]=[s["vm"] for s in result["samples"][:2]]
        if suite in {"typed","abi"}:
            assert result==load(f"pairs/{suite}-two")
            control=load(f"pairs/{suite}-control")
            assert not validate(suite,control,pins,"control")
            assert control["samples"]==load(suite+"-identity")["samples"]
        expected={"steps":steps,"gas":gas,rc:checks}
        if holes:
            expected["holes"]=holes
        print("two",suite,stats(changes))
        assert stats(changes)==expected
        if suite=="typed":
            assert ("cases::cases::equal_96","steps",2359,1237) in changes
            assert ("cases::cases::equal_257","steps",6223,3081) in changes
            assert not any("custom_" in n for n,k,x,y in changes)
        elif suite=="abi":
            assert ("contract::contract::same_equal_1024","steps",23687,10856) in changes
            assert ("contract::contract::same_head_1024","steps",4236,4220) in changes
            assert ("contract::contract::records_equal_257","steps",17096,13961) in changes
            assert all(y-x==9 for n,k,x,y in changes if k=="holes")
        elif suite=="language":
            assert ("cairo_level_tests::events::test_pop_log","steps",382,318) in changes
            assert all(n.startswith("cases::") for n,k,x,y in changes if y>x)
            assert stats([d for d in changes if d[0].startswith("cairo_level_tests::")])=={
                "steps":(23,0),"gas":(23,0),rc:(20,0)}
        else:
            assert max(y-x for n,k,x,y in changes if k=="steps")==31
    suites["stark"]=[{n:v for n,v in suite.items() if n.startswith("cairo_level_tests::")}
                     for suite in suites["language"]]
    pilots=load("pairs/pilots")
    assert set(pilots)=={"gate","gate4","gated","empty","two","two_gate","empty_gate"}
    for label,pilot in pilots.items():
        for suite,run in pilot["counts"].items():
            original,selected=suites[suite]
            new={k:v.copy() for k,v in original.items()}
            for name,key,x,y in run["changes"]:
                assert new[name].get(key,0)==x and x!=y and y>=0
                if y==0 and key.startswith("builtin."):
                    new[name].pop(key)
                else:
                    new[name][key]=y
            assert core.checksum(new)==run["digest"]
            assert sorted(map(list,measure.diff(original,new)))==sorted(run["changes"])
            if label=="two":
                assert new==selected
    replay_equal.check(True)
