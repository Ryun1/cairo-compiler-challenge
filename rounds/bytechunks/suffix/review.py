"""Review the isolated aligned ByteSpan experiment and its rejected pilot."""
import argparse
import sys
import tempfile
from pathlib import Path
from suite import HOME,cases,source,run,FINAL,bench
import artifacts
import callers
sys.path.insert(0,str(HOME.parent.parent/"bytestream"))
import checks
from checks import load,measure

BASE="5548d5c042df06c10d34b6b8baf169a8be3a14da"
PILOT="fd7eef9251cc947c4f37c4d0a4ef57d5ae732393"
AFTER="001dfaede8d50f06f3d42766cc6b57bc9a507157"
RC="builtin.range_check_builtin"


def broad(folder,pins,steps):
    lang=load(folder,"language")
    assert lang["revisions"]==pins and lang["application"]
    assert lang["source"]==checks.sha(checks.examples.source())
    assert not measure.verify(lang)
    vm=lang["samples"][0]["vm"]
    assert len(vm)==146 and sum(s.startswith("cairo_level_tests::") for s in vm)==87
    assert vm==load(HOME.parent,"language")["samples"][1]["vm"]
    core=load(folder,"core")
    assert core["revisions"]==pins and core["abba"][0]==load(HOME.parent,"core")["abba"][1]
    changes=checks.core.review(core)
    case="core::test::byte_array_test::test_span_equality"
    assert [case,"steps",2498,steps] in changes
    assert all(name==case and x>y for name,key,x,y in changes)


def previous(pins):
    folder=HOME/"pilot"
    data=load(folder,"typed-one")
    assert data==load(folder,"typed-two")
    args=data["revisions"]
    assert args["A"]==pins["A"] and args["B"]["commit"]==PILOT
    assert args["B"]["binary"]==pins["A"]["binary"]
    assert data["source"]==checks.sha(cases.source())
    changes=measure.verify(data)
    assert checks.stats("pilot",changes)=={RC:(1,0),"gas":(1,14),"holes":(1,14),"steps":(1,14)}
    assert ("cases::cases::match_96","holes",1,113) in changes
    abi=load(folder,"abi-pilot")
    assert abi["source"]==checks.sha(source("abi")) and abi["revisions"]==args
    assert ("contract::contract::tail_1024","steps",95207,2145) in measure.verify(abi)
    pilots=load(folder,"summary")
    assert len(pilots)==37
    assert pilots["baseline-branch"]["vm"]["full"]["holes"]==113
    assert pilots["factor-small-branch"]["vm"]["full"]["holes"]==1
    broad(folder,args,942)
    return args["B"]


def programs(pins,pilot,rebuild):
    sizes=load(HOME,"sizes")
    if rebuild:
        assert sizes==artifacts.collect()
    assert [sizes[a]["words"] for a in ("baseline","pilot","candidate")]==[2449,2631,2744]
    for name in ("cc","sc","source"):
        assert len({row[name] for row in sizes.values()})==1
    layout=None
    for a,pin in (("baseline",pins["A"]),("pilot",pilot),("candidate",pins["B"])):
        row=sizes[a]
        assert row["pin"]=={k:v for k,v in pin.items() if k!="binary"}
        path=HOME.parent/"stream_after" if a=="baseline" else HOME/("stream_"+a)
        for ext in ("casm","sierra"):
            f=path.with_suffix("."+ext)
            assert row[ext]==bench.digest(f)
        assert row["source"]==bench.digest(HOME.parent/"stream.cairo")
        fields=[s for s in f.read_text().splitlines()
                if s.startswith("type core::byte_array::")]
        assert len(fields)>=4
        if layout is None:
            layout=fields
        assert layout==fields


def review(rebuild):
    suites={}
    for tag,r,g,h,s in (("typed",1,15,1,15),("abi",19,67,33,67),
                        ("window",111,141,133,141),("malformed",60,60,60,60)):
        text=cases.source() if tag=="typed" else source(tag)
        cls=tag in ("abi","window")
        data,changes=checks.paired(HOME,text,tag+"-",cls)
        assert checks.stats(tag,changes)=={RC:(r,0),"gas":(g,0),"holes":(h,0),"steps":(s,0)}
        if tag=="typed":
            pins=data["revisions"]
            assert [pins[a]["commit"] for a in "AB"]==[BASE,AFTER]
            assert pins["A"]["binary"]==pins["B"]["binary"]
        assert pins==data["revisions"]
        if cls:
            a,b=map(data["classes"].get,"AB")
            assert all(a[k]==b[k] for k in ("abi","selectors","tool"))
            assert (a["words"],b["words"])=={"window":(1728,1876),"abi":(1519,1234)}[tag]
            if rebuild:
                assert run(tag,FINAL)==data
        if tag in ("typed","abi"):
            old=load(HOME.parent,"abi-one" if cls else "one")
            assert old["samples"][1]["vm"]==data["samples"][0]["vm"]
        suites[tag]=changes
    assert ("contract::contract::tail_1024","steps",95207,2156) in suites["abi"]
    assert ("window::window::aligned_3100","steps",287688,7910) in suites["window"]
    assert ("window::window::tail_3100","steps",287655,6132) in suites["window"]
    data,changes=checks.paired(HOME,source("window"),"cumulative-",True)
    assert data["samples"][1]==load(HOME,"window-one")["samples"][1]
    assert data["revisions"]["A"]["commit"]==checks.BASE and data["revisions"]["B"]==pins["B"]
    assert data["revisions"]["A"]["binary"]==pins["B"]["binary"]
    a,b=map(data["classes"].get,"AB")
    assert all(a[k]==b[k] for k in ("abi","selectors","tool"))
    assert (a["words"],b["words"])==(1505,1876)
    assert checks.stats("cumulative",changes)=={
        RC:(130,7),"gas":(130,23),"holes":(137,16),"steps":(129,24)}
    broad(HOME,pins,1229)
    pilot=previous(pins)
    programs(pins,pilot,rebuild)
    callers.mutations()
    with tempfile.TemporaryDirectory() as td:
        f=Path(td)/"Dispatch.lean"
        f.write_text((HOME.parent/"Bytes.lean").read_text()+(HOME/"Aligned.lean").read_text())
        checks.lean(f,18)


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    parser=argparse.ArgumentParser()
    parser.add_argument("--rebuild",action="store_true")
    review(parser.parse_args().rebuild)
