"""Reconfirm release counter provenance, scope and typed literal CASM records."""
import argparse
import hashlib
import json
from pathlib import Path

import arithmetic
import sections
import validate
import emit
import gas
from examples import HERE, bench, source
import core

A = "7778a7e5cd35ddd872431785164429f0a9b59a9e"
S = "4d77e365d0e48c172ae365f3bb8fe3de570239e7"
B = "7649eae2d3b030991fb471c470b15759cdfaea02"
PILOT = "76c04341bb0a2ee5c32e250b4d1e8b2ec226f0b5"
DEBUG = "core::test::fmt_test::test_format_debug"


def load(label):
    return json.loads((HERE/(label+".json")).read_text())


def differences(changes,suffix):
    return {k:(x,y) for n,k,x,y in changes if n.endswith("::"+suffix)}


def run(data,fixture):
    s=fixture()
    assert data["source"]==hashlib.sha256(s.encode()).hexdigest()
    assert not data["application"]
    assert len(data["samples"][0]["vm"])==s.count("#[test]")
    return bench.verify(data)


def apply(data,changes):
    result={k:dict(v) for k,v in data.items()}
    for n,k,x,y in changes:
        assert result[n].get(k,0)==x and x!=y
        if k.startswith("builtin.") and y==0:
            result[n].pop(k)
        else:
            result[n][k]=y
    return result


def history():
    hist=load("historical")
    revisions=[hist["revisions"][arm]["commit"] for arm in "AB"]
    assert revisions==["8d593945cf5f5dd2e48adfc9d8a7825e1698b9f1",
                       "5a8e6a2ef9a97106d0b9cb0a0820068b2707e7c2"]
    changes=run(hist,sections.source)
    assert {n.split("::")[-1] for n,k,x,y in changes}=={"long","short","all_in_one"}
    assert differences(changes,"long")=={
        "steps":(727,835),"holes":(220,385),"gas":(108680,128540)}
    prior=load("../selection/core")
    assert prior["revisions"]["B"]["commit"]==A
    before=apply(prior["baseline"],core.review(prior))
    pilot=load("split_pilot")
    assert pilot["baseline"]==prior["revisions"]["B"]
    assert pilot["candidate"]["commit"]==S
    assert pilot["before"]==core.checksum(before)
    assert pilot["after"]==core.checksum(apply(before,pilot["changes"]))
    adverse=[(k,x,y) for n,k,x,y in pilot["changes"] if y>x]
    assert sorted(adverse)==[("gas",13450,13850),("holes",84,85),("holes",1935,1941),
                             ("steps",132,136)]
    for label,fixture in (("split_examples",source),("split_sections",sections.source)):
        data=load(label)
        assert data["revisions"]=={"A":pilot["baseline"],"B":pilot["candidate"]}
        assert all(x>y for n,k,x,y in run(data,fixture))
    return prior,before


def artifacts(rebuild):
    observed=load("sizes")
    if rebuild:
        assert observed==emit.compile_all()
    for tree,commit in zip(("selection","numerals"),(A,B)):
        record=observed[tree]
        assert record["pin"]["commit"]==commit
        for name in emit.F:
            saved=record["programs"][name]
            assert saved["source"]==bench.digest(HERE/(name+".cairo"))
            if name in ("projection","project"):
                assert saved["sierra"]==bench.digest(HERE/f"{tree}_{name}.sierra")
    old,new=[observed[t]["programs"] for t in ("selection","numerals")]
    assert old["formatting"]==new["formatting"]
    assert (old["project"]["words"],new["project"]["words"])==(125,15)
    assert (old["formatting"]["words"],new["formatting"]["words"])==(648,648)
    assert (old["packing"]["words"],new["packing"]["words"])==(3476,1893)
    assert (old["projection"]["words"],new["projection"]["words"])==(98,17)
    for label,programs in (("selection",old),("numerals",new)):
        assert bench.digest(HERE/f"{label}_project.casm")==programs["project"]["casm_offsets"]
        pilot=load("pilot/sizes")[label]["programs"]
        for code in ("project","projection"):
            assert pilot[code]==programs[code]
    assert "u128s_from_felt252" in (HERE/"selection_project.sierra").read_text()
    assert "u128s_from_felt252" not in (HERE/"numerals_project.sierra").read_text()
    assert "bounded_int_div_rem<u32, BoundedInt<10, 10>>" in (HERE/"numerals_projection.sierra").read_text()
    validate.check((HERE/"numerals_project.casm").read_text())
    validate.digit((HERE/"numerals_projection.casm").read_text())


def summarize(label,changes):
    names = {n for n,k,x,y in changes}
    adverse = {n for n,k,x,y in changes if y>x}
    costs = {k:sum(y-x for n,key,x,y in changes if key==k) for k in sorted({k for n,k,x,y in changes})}
    print(label,"changed",len(names),"adverse",len(adverse),"counter deltas",costs)
    for row in changes:
        if row[2]<row[3]:
            print("Adverse",*row)


def pilots(prior,before,rebuild):
    trial=load("pilot/core")
    assert trial["revisions"]["A"]==prior["revisions"]["B"]
    assert trial["revisions"]["B"]["commit"]==PILOT
    assert trial["baseline"]==before
    diff=core.review(trial)
    assert sum(k=="steps" and x<y for n,k,x,y in diff)==15
    assert sum(k=="holes" and x<y for n,k,x,y in diff)==34
    assert sum(k=="gas" and x<y for n,k,x,y in diff)==28
    for name,fixture in (("examples",source),("arithmetic",arithmetic.source),("sections",sections.source)):
        data=load("pilot/"+name)
        assert data["revisions"]==trial["revisions"]
        run(data,fixture)
    diag=load("pilot/diagnostic")
    assert diag["revisions"]==trial["revisions"]
    assert diag["samples"]==[dict(arm=a,gas=[3930,27470,105800 if a=="A" else 93740]) for a in "ABBA"]
    if rebuild:
        assert diag==gas.measure()
    for test in ("unchanged","unsigned"):
        raw=(HERE/"pilot"/(test+".txt")).read_text()
        assert gas.PATTERN.findall(raw)==[("3930","27470","93740")]
        assert "86 passed; 1 failed" in raw
    for test,estimate,holes in (("split",57000,5),("adjusted",57120,17)):
        raw=(HERE/"pilot"/(test+".txt")).read_text()
        counter=bench.parse(raw,87)[gas.NAME]
        assert (counter["gas"],counter["holes"])==(estimate,holes)
    print("Rejected pilots confirmed")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--rebuild",action="store_true",help="Re-emit standalone programs and reproduce the rejected checkpoint diagnostic")
    args = p.parse_args()
    if not __debug__:
        raise ValueError("Enable Python assertions")
    prior,before=history()
    pilots(prior,before,args.rebuild)
    data=load("core")
    pins=data["revisions"]
    assert pins["A"]==prior["revisions"]["B"]
    assert pins["B"]["commit"]==B
    assert data["baseline"]==before
    diff=core.review(data)
    summarize("core",diff)
    assert sorted((n.split("::")[-1],k,x,y) for n,k,x,y in diff if y>x)==[
        ("test_egcd","holes",37,45),("test_reverse","holes",1935,1941),
        ("test_span_slice_is_empty","holes",84,85)]
    for metric,count in (("steps",45),("gas",45),("holes",33),("builtin.range_check_builtin",43)):
        assert sum(k==metric and x>y for n,k,x,y in diff)==count
    after=apply(before,diff)
    combined=list(core.diff(prior["baseline"],after))
    assert prior["revisions"]["A"]["commit"]=="f8bc09b8fd32a6452fe9d41485df1f833f7223a9"
    assert all(k=="holes" or x>y for n,k,x,y in combined)
    assert sum(k=="steps" for n,k,x,y in combined)==100
    assert sum(k=="gas" for n,k,x,y in combined)==101
    print("Debug",before[DEBUG],"→",after[DEBUG])
    for label,fixture in (("examples",source),("arithmetic",arithmetic.source),("sections",sections.source)):
        report=load(label)
        assert report["revisions"]==pins
        changes=run(report,fixture)
        summarize(label,changes)
        assert all(x>y for n,k,x,y in changes)
        names={n.split("::")[-1] for n,k,x,y in changes if k=="steps"}
        assert len(names)=={"examples":47,"arithmetic":5,"sections":5}[label]
        if label=="examples":
            assert {f"base_{i}" for i in range(2,37)}<=names
            assert not any(n.startswith(("dec_", "hex_")) for n in names)
            for sample,expected in zip(report["samples"][:2],[(23326,4117,2610,2552620),(18793,3612,1860,2041770)]):
                rows=[value for n,value in sample["vm"].items() if "::base_" in n]
                assert len(rows)==35
                assert tuple(sum(x[k] for x in rows) for k in ("steps","holes","builtin.range_check_builtin","gas"))==expected
        if label=="arithmetic":
            assert all(n.endswith("_examples") for n in names)
        if label=="sections":
            assert differences(changes,"all_in_one")==differences(diff,"test_format_debug")
        else:
            control=load("control" if label=="examples" else "control_units")
            assert control["revisions"]=={a:pins["A"] for a in "AB"}
            assert not run(control,fixture)
            assert report["samples"][0]==control["samples"][0]
    assert load("examples")==load("repeat")
    language=load("language")
    old=load("../selection/language-one")
    assert language["application"] and language["source"]==old["source"]
    assert language["revisions"]==pins and old["revisions"]["B"]==pins["A"]
    bench.verify(old)
    assert language["samples"][0]["vm"]==old["samples"][1]["vm"]
    assert len(language["samples"][0]["vm"])==146
    changes=bench.verify(language)
    summarize("language",changes)
    assert all(x>y and n.startswith("cairo_level_tests::") for n,k,x,y in changes)
    assert len({n for n,k,x,y in changes})==8
    assert len([n for n in language["samples"][0]["vm"] if n.startswith("cairo_level_tests::")])==87
    for sample in language["samples"]:
        assert sample["vm"][gas.NAME]["gas"]==57000
        assert sample["vm"]["cairo_level_tests::keccak::test_keccak_byte_array"]["syscall.Keccak"]==3
    artifacts(args.rebuild)


if __name__=="__main__":
    main()
