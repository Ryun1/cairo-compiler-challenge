"""Check paired releases, arithmetic and application controls and fresh Lean proofs."""
import json
from pathlib import Path
import subprocess
import tempfile

import fixtures
import partitions
import contract
import translation
import classes
import core
from measure import digest, verify

HERE=Path(__file__).resolve().parent
BASE="19b5e46f3a46d83eeef0b9f83187faa7a3d0ecff"
PILOT="e523701921f3642a09362858782cac2e8232ee74"
FIRST="f6ee2fd67c129ae48ce57025bc1fd74230c54c0f"
FINAL="7c2dd2c336ed0b4dfa0a5d88b72818ed638d8d7f"
RC="builtin.range_check_builtin"


def load(name):
    return json.loads((HERE/(name+".json")).read_text())


def guards():
    with tempfile.TemporaryDirectory() as folder:
        source=Path(folder)/"Proof.lean"
        source.write_text("\n".join((HERE/p).read_text() for p in
                                    ("../Region.lean","Wide.lean","Guards.lean")))
        result=subprocess.check_output(["lean","-DwarningAsError=true",source],text=True,timeout=90)
        assert "sorryAx" not in result
        for theorem in ("high_guard","weight_fits","field_prefix","typed_prefix",
                        "debit_prefix","cost_default"):
            assert f"'Wide.{theorem}' depends on axioms:" in result


def pair(data,source,count):
    import hashlib
    assert not data["application"]
    assert data["source"]==hashlib.sha256(source.encode()).hexdigest()
    assert source.count("#[test]")==count==len(data["samples"][0]["vm"])
    return verify(data)


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    first,final=load("one"),load("selected_fixtures_one")
    assert first==load("two") and first["samples"]==final["samples"]
    assert first["revisions"]["A"]==final["revisions"]["A"]
    for candidate,data in ((FIRST,first),(FINAL,final)):
        assert [data["revisions"][k]["commit"] for k in "AB"]==[BASE,candidate]
        assert data["machine"]==first["machine"]
    pilot=load("pilot")
    assert pilot["revisions"]["A"]==first["revisions"]["A"]
    assert pilot["revisions"]["B"]["commit"]==PILOT
    assert pilot["samples"][0]==first["samples"][0]
    assert pilot["machine"]==first["machine"]
    assert len([1 for _,k,x,y in pair(pilot,fixtures.source(),82) if k=="gas" and x<y])==15
    for group,control,initial,source,count in (
        ("fixtures","control","one",fixtures.source(),82),
        ("partitions","partition_control","partition_initial",partitions.source(),41),
    ):
        aa=load(control)
        assert aa["revisions"]["A"]==aa["revisions"]["B"]==first["revisions"]["A"]
        assert not pair(aa,source,count)
        early=load(initial)
        assert early["revisions"]==first["revisions"]
        assert not any(k=="gas" and y>x for _,k,x,y in pair(early,source,count))
        result=load(f"selected_{group}_one")
        assert result==load(f"selected_{group}_two")
        assert result["machine"]==aa["machine"]==early["machine"]==first["machine"]
        assert result["revisions"]==final["revisions"]
        assert result["samples"][0]==aa["samples"][0]==early["samples"][0]
        changes=pair(result,source,count)
        assert not any(k=="gas" and y>x for _,k,x,y in changes)
        adverse=[(n,k,x,y) for n,k,x,y in changes if x<y]
        assert all(k=="holes" or "early_" in n or "fail_" in n for n,k,x,y in adverse)
        print(group,count,"tests, rises",[(k,sum(field==k for _,field,_,_ in adverse))
                                          for k in ("steps",RC,"holes")])
        a,b=[sample["vm"] for sample in result["samples"][:2]]
        if group=="fixtures":
            for graph in fixtures.GRAPHS:
                name="cases::cases::success_"+graph
                if graph.startswith("flat_") and int(graph[5:])<9:
                    assert a[name]==b[name]
                else:
                    assert b[name][RC]==24 and b[name]["steps"]<a[name]["steps"]
            for name in ("negative_controls","observations","difference_overflow",
                         "first_root_overflow","cancellation"):
                assert a["cases::cases::"+name]==b["cases::cases::"+name]
            assert b["cases::cases::long_zero"][RC]==2
        else:
            assert a["cases::cases::ok_open"]==b["cases::cases::ok_open"]
            for name in ("debit","reverse_debit","roots","reverse","running"):
                assert b["cases::cases::ok_"+name][RC]==48
    for prefix,base in (("",first),("selected_",final)):
        app=load(prefix+"language")
        assert app==load(prefix+"repeat") and app["application"]
        assert app["source"]==load("../../language/one")["source"]
        assert len(app["samples"][0]["vm"])==146 and not verify(app)
        library=load(prefix+"core")
        assert not core.review(library)
        artifacts=load(prefix+"classes")
        classes.review(artifacts)
        assert artifacts["samples"][0]["classes"]==artifacts["samples"][1]["classes"]
        orders=load(prefix+"orders")
        contract.review(orders)
        before,after=orders["trials"][1]["samples"][:2]
        if prefix:
            assert orders["runner"]==digest(HERE/"selected.py")
            assert before==load("orders")["trials"][1]["samples"][0]
            assert all(after["vm"][n][k]<row[k] for n,row in before["vm"].items()
                       for k in ("gas","steps",RC))
        else:
            assert before==after|dict(arm="A")
        for data in (app,library,artifacts,orders):
            assert data["machine"]==base["machine"]
            for arm in "AB":
                for key in ("tree","commit","cargo_lock"):
                    assert data["revisions"][arm][key]==base["revisions"][arm][key]
                if data is not artifacts:
                    assert data["revisions"][arm]["binary"]==base["revisions"][arm]["binary"]
                if data is orders:
                    assert data["revisions"][arm]["driver"]==artifacts["revisions"][arm]["driver"]
    guards()
    compiled=load("translation")
    assert compiled["compiler"]["commit"]==FINAL
    translation.review(compiled)


if __name__=="__main__":
    main()
