"""Replay retained arithmetic-region evidence without rebuilding the compiler."""
import hashlib
import json
from pathlib import Path

import fixtures
import variants
import contract
import translation
import classes
import core
from measure import verify

HERE=Path(__file__).resolve().parent
BASELINE="fbf9cda8207660f167c57b81429b8d4ded5a5fe5"
CANDIDATE="19b5e46f3a46d83eeef0b9f83187faa7a3d0ecff"


def load(name):
    return json.loads((HERE/(name+".json")).read_text())


def pair(data,source,application=False):
    code=source()
    assert data["application"]==application
    assert data["source"]==hashlib.sha256(code.encode()).hexdigest()
    assert len(data["samples"][0]["vm"])==code.count("#[test]")+(87 if application else 0)
    return verify(data)


def main():
    if not __debug__:
        raise RuntimeError("Run with assertions")
    ab=load("one")
    revisions=ab["revisions"]
    assert [revisions[k]["commit"] for k in "AB"]==[BASELINE,CANDIDATE]
    for stem,source,control,repeat in (("one",fixtures.source,"control","two"),
                                       ("variants",variants.source,"variant_control","variant_repeat")):
        data=load(stem)
        assert data==load(repeat) and data["revisions"]==revisions
        aa=load(control)
        assert not pair(aa,source)
        assert aa["samples"][0]==data["samples"][0]
        assert aa["revisions"]["A"]==aa["revisions"]["B"]==revisions["A"]
        assert data["machine"]==aa["machine"]==ab["machine"]
        changes=pair(data,source)
        assert all(k=="steps" or x>y for _,k,x,y in changes)
        regressions=[(n,x,y) for n,k,x,y in changes if k=="steps" and x<y]
        assert all("early_" in n or "fail_" in n for n,x,y in regressions)
        print(stem,len(data["samples"][0]["vm"]),"tests, step rises",len(regressions))
    old,new=[row["vm"] for row in ab["samples"][:2]]
    for g,w in translation.CASES:
        name=f"cases::cases::success_{g}_{w}"
        assert new[name]["builtin.range_check_builtin"]==24
        assert old[name]["steps"]>new[name]["steps"]
    for n,counters in old.items():
        if n.endswith(("observations","negative_controls","cancellation","width_overflow",
                       "difference_overflow","first_overflow")):
            assert new[n]==counters
    language=load("language")
    assert language==load("repeat") and language["revisions"]==revisions
    assert language["source"]==load("../language/one")["source"]
    assert language["application"] and len(language["samples"][0]["vm"])==146
    changes=verify(language)
    assert {n.split("::")[-1] for n,k,x,y in changes}=={"unpack_0","unpack_8","unpack_32","unpack_96"}
    assert [(k,x,y) for n,k,x,y in changes if y>x]==[("gas",3870,3970),("steps",39,40)]
    library=load("core")
    assert not core.review(library) and library["revisions"]==revisions
    artifacts=load("classes")
    classes.review(artifacts)
    assert artifacts["samples"][0]["classes"]==artifacts["samples"][1]["classes"]
    orders=load("orders")
    contract.review(orders)
    compiled=load("translation")
    for data in (language,library,artifacts,orders):
        assert data["machine"]==ab["machine"]
        for arm in "AB":
            for key in ("tree","commit","cargo_lock"):
                assert data["revisions"][arm][key]==revisions[arm][key]
            if data is orders:
                assert data["revisions"][arm]["driver"]==artifacts["revisions"][arm]["driver"]
                assert data["revisions"][arm]["binary"]==revisions[arm]["binary"]
    assert compiled["compiler"]["commit"]==CANDIDATE
    translation.review(compiled)


if __name__=="__main__":
    main()
