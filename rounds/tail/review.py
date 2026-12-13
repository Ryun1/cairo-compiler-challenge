"""Inspect both the budget boundary and all resource changes."""
import hashlib
import json
from check import HERE,source
from measure import digest,verify


def load(name):
    return json.loads((HERE/(name+".json")).read_text())


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    control,ab,lib=map(load,("control","one","library"))
    assert ab==load("two") and not verify(control)
    for data in (control,ab,lib):
        assert data["machine"]==control["machine"]
        assert data["source"]==hashlib.sha256(source().encode()).hexdigest()
        assert data["revision"]==control["revision"]
        assert data["revision"]["source"]==digest(HERE/"execute.rs")
        assert data["revision"]["commit"]=="cf0b47df83f8ba246eb7a599fabd26fdb3973bf5"
        assert [r["budget"] for r in data["samples"]]==([0]*4 if data is control else [0,256,256,0])
    vm=ab["samples"][0]["vm"]
    assert len(vm)==158 and len(control["samples"][0]["vm"])==71
    assert all(vm[k]==v for k,v in control["samples"][0]["vm"].items())
    delta=verify(ab)
    assert all(n.startswith("cases::") for n,k,x,y in delta)
    assert [(n,k,x,y) for n,k,x,y in delta if x<y]==[("cases::cases::early_overflow","holes",1,2)]
    assert sum(k=="steps" for _,k,_,_ in delta)==21
    assert ("cases::cases::distinct_2048","steps",40982,38933) in delta
    assert len(lib["samples"][0]["vm"])==738
    prefix="core::test::language_features::for_test::test_for_loop_range"
    assert sorted(verify(lib))==[(prefix,"gas",38860,37960),(prefix,"steps",367,358)]
    for data in (ab,lib):
        for row in data["samples"][:2]:
            print(row["budget"],row["statements"])
        for d in verify(data):
            print(*d)


if __name__=="__main__":
    main()
