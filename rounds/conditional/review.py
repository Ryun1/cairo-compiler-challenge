"""Replay typed and broad paired outcomes and independent Lean and emitted-code checks."""
import argparse
from collections import Counter
import hashlib
import json
import re

from cases import HERE, PAIRS, source, program, examples, digest, verify
import emit
import validate

A="f3df15a2ff3891e0e3b3cb13fd2ae4d14e76c875"
B="859c544e7ce899225097680c77f28b95c893277e"


def load(label):
    return json.loads((HERE/(label+".json")).read_text())


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def counters():
    measured=load("filtered")
    assert measured==load("repeat")
    pins=measured["revisions"]
    assert [pins[a]["commit"] for a in "AB"]==[A,B]
    for label in ("control","filtered","small","default","broad","core"):
        data=load(label)
        assert data["driver"]==digest(HERE.parent/"tail/execute.rs")
        assert data["kind"]==label
        assert data["revisions"]==({a:pins["A"] for a in "AB"} if label=="control" else pins)
        budget={"default":0,"small":16}.get(label,256)
        for sample in data["samples"]:
            assert sample["budget"]==budget
            assert len(sample["vm"])=={"core":738,"broad":146}.get(label,172)
        changes=verify(data)
        print(label,data["samples"][0]["statements"],data["samples"][1]["statements"])
        if label!="core":
            assert data["source"]==sha(examples.source() if label=="broad" else source())
        if label in ("default","small","control","core"):
            assert not changes
            assert data["samples"][0]["statements"]==data["samples"][1]["statements"]
            if label!="core":
                assert data["samples"][0]["vm"]==measured["samples"][0]["vm"]
            continue
        if label=="broad":
            names={n for n,k,x,y in changes}
            assert sum(n.startswith("cairo_level_tests::") for n in data["samples"][0]["vm"])==87
            assert names=={"cases::cases::"+n for n in ("records_0","records_8","records_32","records_96",
                                                         "bad_code","nonzero_flag","truncated")}
            assert ("cases::cases::records_96","steps",3819,3598) in changes
            assert ("cases::cases::records_96","builtin.range_check_builtin",529,485) in changes
            for row in changes:
                print(*row)
        else:
            untouched={n.split("::")[-1] for n in data["samples"][0]["vm"] if n not in {m for m,k,x,y in changes}}
            assert untouched=={"control_trace","control_debit","control_two","control_same"}
            assert ("cases::cases::all_96_64","steps",3969,3601) in changes
            assert ("cases::cases::overflow_then_bad_64","steps",82,104) in changes
            for field,down,up in (("steps",84,84),("gas",82,86),("holes",0,0),
                                  ("builtin.range_check_builtin",48,120)):
                d=[y-x for n,k,x,y in changes if k==field]
                assert sum(x<0 for x in d)==down and sum(x>0 for x in d)==up
                print(field,down,"improved",up,"worse",min(d,default=0),max(d,default=0))
    return pins


def artifacts(pins,rebuild):
    sizes=load("sizes")
    if rebuild:
        assert sizes==emit.emit()
    assert sizes["pin"]=={k:v for k,v in pins["B"].items() if k!="binary"}
    assert sizes["source"]==digest(HERE.parent/"tailproof/frontend.rs")
    for a,b in PAIRS:
        row=sizes[str(a)]
        assert row["source"]==sha(program(a,b))
        assert (row["0"]["words"],row["256"]["words"])==((223,478) if a==64 else (226,479))
    for budget in ("0","256"):
        for ext in ("sierra","casm"):
            assert sizes["64"][budget][ext]==digest(HERE/f"budget{budget}.{ext}")
        text=(HERE/f"budget{budget}.sierra").read_text()
        names=dict(re.findall(r'^libfunc (\[\d+\]) = (\w+)',text,re.M))
        loop=text[text.index("F1:\n"):text.index("F2:\n")]
        ops=Counter(names[k] for k in re.findall(r'^(\[\d+\])\(',loop,re.M))
        assert ops["u128_overflowing_add"]==1
        assert ops["array_snapshot_pop_front"]==3*ops["withdraw_gas"]
        assert ops["u32_try_from_felt252"]==ops["withdraw_gas"]
        if budget=="0":
            assert ops["u64_try_from_felt252"]==ops["withdraw_gas"]==1
        else:
            assert ops["felt252_add"]==ops["withdraw_gas"]==ops["u128s_from_felt252"]==2
            assert ops["u64_try_from_felt252"]==3 and ops["array_len"]==ops["felt252_mul"]==1
    validate.check()


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    p=argparse.ArgumentParser()
    p.add_argument("--rebuild",action="store_true")
    artifacts(counters(),p.parse_args().rebuild)
