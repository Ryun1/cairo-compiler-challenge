"""Recheck exact references, consistency, failures, size and verification artifacts."""
import argparse
import hashlib
import json
import subprocess

import emit
import replay_equal
import two
from measure_pairs import HERE, data_source, measure

BASE="c06331688d5c1b677c9b4969c330dbb34461ab03"
CANDIDATE="bf3bb92ef34a4cee36b56789f332de7a195bb24d"
RC="builtin.range_check_builtin"


def load(name):
    return json.loads((HERE/(name+".json")).read_text())


def validate(suite,run,pins,mode):
    assert run["pins"]==pins
    assert run["suite"]==suite and run["mode"]==mode
    changes=measure.verify(run)
    vm=run["samples"][0]["vm"]
    if suite!="core":
        text=data_source(suite)
        assert run["source"]==hashlib.sha256(text.encode()).hexdigest()
        assert len(vm)==text.count("#[test]")+(87 if suite=="language" else 0)
    if suite=="language":
        assert vm==load("../bytestream/language")["samples"][0]["vm"]
    if suite=="core":
        assert len(vm)==738 and vm==load("../bytestream/core")["baseline"]
    return changes


def stats(changes):
    out={}
    for key in sorted({key for _,key,_,_ in changes}):
        values=[y-x for _,k,x,y in changes if k==key]
        out[key]=(sum(v<0 for v in values),sum(v>0 for v in values))
    return out


def check(rebuild=False):
    sizes=load("sizes")
    pins=sizes["pins"]
    assert pins["base"]["commit"]==BASE and pins["candidate"]["commit"]==CANDIDATE
    assert pins["source"]==measure.digest(HERE/"driver.rs")
    emit.validate(sizes)
    if rebuild:
        assert sizes==emit.generate()
    for suite,n,step_counts,gas_counts,rc_counts,hole_counts in (
        ("typed",243,(174,0),(174,0),(147,26),None),
        ("abi",99,(64,14),(64,14),(64,14),None),
        ("language",146,(7,24),(7,24),(7,24),(2,0)),
        ("core",738,(50,30),(50,33),(38,42),(39,5)),
    ):
        result=load(suite+"-one")
        baseline=result["samples"][0]
        assert len(baseline["vm"])==n
        changes=validate(suite,result,pins,"paired")
        if suite in {"typed","abi"}:
            assert result==load(suite+"-two")
            for k in ("control","identity"):
                control=load(suite+"-"+k)
                assert not validate(suite,control,pins,k)
                assert all(s["sizes"]==baseline["sizes"] and s["vm"]==baseline["vm"]
                           for s in control["samples"])
        counts=stats(changes)
        expected={"steps":step_counts,"gas":gas_counts,RC:rc_counts}
        if hole_counts:
            expected["holes"]=hole_counts
        print(suite,n,counts)
        assert counts==expected
        if suite=="typed":
            assert ("cases::cases::equal_96","steps",2359,1244) in changes
            assert ("cases::cases::equal_257","steps",6223,2987) in changes
            assert not any("custom_" in name for name,k,x,y in changes)
            assert max(y-x for name,k,x,y in changes if k==RC)==1
        if suite=="abi":
            for name,x,y in (("same_equal_1024",23687,10863),("same_head_1024",4236,4219),
                             ("records_equal_257",17096,13867)):
                assert ("contract::contract::"+name,"steps",x,y) in changes
            assert max(y-x for name,k,x,y in changes if k=="steps")==5
        if suite=="language":
            assert ("cairo_level_tests::storage_access::write_read_byte_arrays",
                    "steps",103067,96474) in changes
            assert ("cairo_level_tests::events::test_pop_log","steps",382,424) in changes
    out=subprocess.check_output(["lean","-DwarningAsError=true",HERE/"Ordered.lean"],text=True)
    print(out)
    assert out.count("axioms")==5 and "sorryAx" not in out and "native" not in out
    replay_equal.check()
    two.verify(load,validate,stats,rebuild)


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    p=argparse.ArgumentParser()
    p.add_argument("--rebuild",action="store_true")
    check(p.parse_args().rebuild)
