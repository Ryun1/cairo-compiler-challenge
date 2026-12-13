"""Check repeated ABBA, controls, emitted shift, loop and full list model."""
import argparse
import sys
from boundary import HOME,BASE,FINAL,suite,bench,cases,source
import emit_rotation
import iteration
import word
sys.path.insert(0,str(HOME.parents[1]/"bytestream"))
import checks
from checks import load,measure

BEFORE="001dfaede8d50f06f3d42766cc6b57bc9a507157"
AFTER="a20912f2e7eaf3b08fd94d5dd513207e97a8fb6f"
RC="builtin.range_check_builtin"


def broad(pins):
    language=load(HOME,"language")
    assert language["revisions"]==pins and language["application"]
    assert language["source"]==checks.sha(checks.examples.source())
    assert not measure.verify(language)
    tests=language["samples"][0]["vm"]
    assert len(tests)==146 and sum(k.startswith("cairo_level_tests::") for k in tests)==87
    assert tests==load(suite.HOME,"language")["samples"][1]["vm"]
    core=load(HOME,"core")
    assert core["revisions"]==pins and core["abba"][0]==load(suite.HOME,"core")["abba"][1]
    changes=checks.core.review(core)
    case="core::test::byte_array_test::test_span_equality"
    assert changes==[[case,k,a,b] for k,a,b in
                     ((RC,85,77),("gas",143920,131000),("holes",221,135),("steps",1229,1116))]


def emitted(pins,rebuild):
    sizes=load(HOME,"sizes")
    if rebuild:
        assert sizes==emit_rotation.measure()
    assert [sizes[a]["words"] for a in ("before","after")]==[2744,2769]
    for name in ("cc","sc","source"):
        assert sizes["before"][name]==sizes["after"][name]
    layout=None
    for arm,key in (("before","A"),("after","B")):
        row=sizes[arm]
        prefix=suite.HOME/"stream_candidate" if key=="A" else HOME/"stream"
        assert row["pin"]=={k:v for k,v in pins[key].items() if k!="binary"}
        assert row["source"]==bench.digest(HOME.parent/"stream.cairo")
        for ext in ("casm","sierra"):
            path=prefix.with_suffix("."+ext)
            assert row[ext]==bench.digest(path)
        fields=[s for s in path.read_text().splitlines() if s.startswith("type core::byte_array::")
                and "U256Split" not in s]
        assert len(fields)>=4
        if layout is None:
            layout=fields
        assert layout==fields
    word.prove(checks.lean)
    iteration.replay()


def review(rebuild=False):
    groups={}
    targets={"typed":(226,{RC:(1,0),"gas":(1,0),"steps":(1,0),"holes":(1,0)}),
             "abi":(81,{}),"malformed":(60,{}),
             "window":(159,{RC:(96,0),"gas":(108,0),"steps":(108,0),"holes":(108,0)}),
             "hidden":(240,{k:(240,0) for k in (RC,"gas","steps","holes")}),
             "adversarial":(2196,{RC:(2188,7),"gas":(2192,4),"steps":(2195,1),"holes":(2196,0)}),
             "cumulative":(159,{RC:(134,7),"gas":(134,19),"steps":(134,19),"holes":(141,0)})}
    for tag,(count,expected) in targets.items():
        task="window" if tag=="cumulative" else tag
        if tag=="typed":
            text=cases.source()
        elif tag in ("adversarial","hidden"):
            text=source(tag)
        else:
            text=suite.source(task)
        cls=task in ("window","abi")
        data,delta=checks.paired(HOME,text,tag+"-",cls)
        assert text.count("#[test]")==count
        assert checks.stats(tag,delta)==expected
        if tag=="typed":
            pins=data["revisions"]
            assert [pins[a]["commit"] for a in "AB"]==[BEFORE,AFTER]
            assert pins["A"]["binary"]==pins["B"]["binary"]
        if tag=="cumulative":
            assert data["samples"][1]==load(HOME,"window-one")["samples"][1]
            assert data["revisions"]["A"]["commit"]==checks.BASE
            assert data["revisions"]["A"]["binary"]==pins["B"]["binary"]
            assert data["revisions"]["B"]==pins["B"]
        else:
            assert data["revisions"]==pins
        if tag in ("typed","window","abi","malformed"):
            assert data["samples"][0]["vm"]==load(suite.HOME,tag+"-one")["samples"][1]["vm"]
        if cls:
            a,b=map(data["classes"].get,"AB")
            assert all(a[k]==b[k] for k in ("tool","abi","selectors"))
            assert (a["words"],b["words"])=={"window":(1876,1859),"abi":(1234,1234),
                                              "cumulative":(1505,1859)}[tag]
            if rebuild and tag!="cumulative":
                assert suite.run(task,FINAL,BASE)==data
        groups[tag]=delta
    assert ("window::window::shift_3100","steps",287688,12903) in groups["window"]
    assert ("window::window::tail_3100","steps",611221,6073) in groups["cumulative"]
    assert max(y-x for n,k,x,y in groups["cumulative"] if k=="steps")==77
    assert [(n,k,x,y) for n,k,x,y in groups["adversarial"] if k=="steps" and y>x]==[
        ("adversarial::adversarial::extreme_15_30_1_0","steps",968,973)]
    assert all("extreme_" in n for n,k,x,y in groups["adversarial"] if y>x)
    pilots=load(HOME,"pilots")
    assert pilots["prototype"]["vm"]["shift_3100"]["holes"]==11291
    assert pilots["selected"]["vm"]["shift_3100"]["holes"]==89
    assert pilots["tiny"]["vm"]["extreme_15_30_1_0"]["steps"]<968
    broad(pins)
    emitted(pins,rebuild)


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    parser=argparse.ArgumentParser()
    parser.add_argument("--rebuild",action="store_true")
    review(parser.parse_args().rebuild)
