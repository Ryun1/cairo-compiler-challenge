"""Recheck both release gates, emitted records and Lean witness obligations."""
import argparse
import hashlib
import json
import subprocess

from cases import HERE, bench, source
import core
import emit
import validate

A="07fe781fb2be8a7b4ab25533af8860ee6c7b6ed6"
B="f3df15a2ff3891e0e3b3cb13fd2ae4d14e76c875"


def load(label):
    return json.loads((HERE/(label+".json")).read_text())


def short(diff):
    return sorted((n.split("::")[-1],k,x,y) for n,k,x,y in diff)


def summarize(label,diff):
    better=lambda key:sum(k==key and x>y for n,k,x,y in diff)
    print(label,"improved steps",better("steps"),"gas",better("gas"))
    for n,k,x,y in short(diff):
        if y>x:
            print("Adverse",n,k,x,y)


def checks():
    current=load("one")
    pins=current["revisions"]
    assert [pins[k]["commit"] for k in "AB"]==[A,B]
    assert current==load("two")
    control=load("control")
    assert control["revisions"]=={a:pins["A"] for a in "AB"}
    assert not bench.verify(control)
    assert current["samples"][0]==control["samples"][0]
    assert current["source"]==control["source"]==hashlib.sha256(source().encode()).hexdigest()
    assert not current["application"] and not control["application"]
    assert len(current["samples"][0]["vm"])==source().count("#[test]")==53
    changes=short(bench.verify(current))
    assert {n for n,k,x,y in changes}=={
        n.split("::")[-1] for n in current["samples"][0]["vm"]
        if n.split("::")[-1].startswith(("bad_report_","mixed_","all_","none_","decode_","reject_"))}
    assert {n for n,k,x,y in changes if k=="steps" and y>x}=={"all_0","none_0","mixed_0"}
    assert {n for n,k,x,y in changes if k=="holes" and y>x}=={"decode_5","decode_6","decode_7"}
    assert ("mixed_96","steps",7456,5087) in changes
    summarize("independent",changes)
    language=load("language")
    prior=load("../pipeline/language-one")
    assert language["application"] and language["source"]==prior["source"]
    assert language["revisions"]==pins and prior["revisions"]["B"]==pins["A"]
    bench.verify(prior)
    before=language["samples"][0]["vm"]
    assert before==prior["samples"][1]["vm"] and len(before)==146
    assert sum(n.startswith("cairo_level_tests::") for n in before)==87
    broad=bench.verify(language)
    assert all(n.startswith("cases::cases::") for n,k,x,y in broad)
    assert [row for row in short(broad) if row[3]>row[2]]==[
        ("nonzero_flag","builtin.range_check_builtin",6,7),
        ("records_0","gas",3870,3970),("records_0","steps",39,40)]
    assert ("records_96","steps",5976,3819) in short(broad)
    assert len({n for n,k,x,y in broad})==12
    summarize("language",broad)
    pilot=load("pilots")
    assert pilot["baseline"]==pins["A"]
    assert short(pilot["trials"]["clean"]["language"])==short(broad)
    assert short(pilot["trials"]["clean"]["cases"])==changes
    previous=load("../pipeline/core")
    data=load("core")
    assert data["revisions"]==pins and previous["revisions"]["B"]==pins["A"]
    core.review(previous)
    assert core.checksum(data["baseline"])==previous["abba"][1]
    diff=core.review(data)
    summarize("core",diff)
    print("Core changes",diff)
    assert all(x>y for n,k,x,y in diff)
    return pins


def artifacts(pins,rebuild):
    sizes=load("sizes")
    if rebuild:
        assert sizes==emit.programs()
    for key,arm in zip(("before","after"),"AB"):
        data=sizes[key]
        assert data["pin"]=={k:v for k,v in pins[arm].items() if k!="binary"}
        for name in ("cursor","payments"):
            assert data[name]["source"]==bench.digest(HERE/(name+".cairo"))
        record=data["records"]
        assert record["source"]==hashlib.sha256(emit.records().encode()).hexdigest()
        for ext in ("casm","sierra"):
            assert record[ext]==bench.digest(HERE/f"{key}.{ext}")
        assert [data[n]["words"] for n in ("records","payments","cursor")]==(
            [356,444,368] if key=="before" else [224,295,451])
        assert (record["pops"],record["decoders"])==((5,2) if arm=="A" else (3,0))
    subprocess.run(["lean","-DwarningAsError=true",HERE.parent/"balances/loops/Tail.lean"],
                   check=True,timeout=120)
    validate.check((HERE/"after.casm").read_text())


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--rebuild",action="store_true",help="Compare freshly generated compiler output")
    args=p.parse_args()
    if not __debug__:
        raise ValueError("Enable Python assertions")
    artifacts(checks(),args.rebuild)
