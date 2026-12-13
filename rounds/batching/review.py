"""Check compiler and source identity, matching repeats, size, and every adverse path."""
from collections import Counter
import hashlib
import json
import sample
from sample import HERE, digest, verify


def load(name):
    return json.loads((HERE/(name+".json")).read_text())


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    control=load("control")
    expected=hashlib.sha256(sample.source().encode()).hexdigest()
    assert control["revision"]["adapter"]==digest(HERE/"execute.rs")
    assert control["revision"]["commit"]=="c4c01eb97f153816e31eaa8d4cbc4b36dc5f440a"
    assert control["source"]==expected and not verify(control)
    assert [s["level"] for s in control["samples"]]==[1]*4
    for name,width in (("pair",2),("quad",4)):
        ab=load(name)
        assert ab==load(name+"2")
        for d,count in [(ab,195),(load(f"lib{width}"),738)]:
            assert d["source"]==expected and d["machine"]==control["machine"]
            assert d["revision"]==control["revision"]
            rows=d["samples"]
            assert [s["level"] for s in rows]==[1,width,width,1]
            assert len(rows[0]["vm"])==count
            changes=verify(d)
            counts=Counter((k,y>x) for n,k,x,y in changes)
            if d is ab:
                assert counts["steps",False]==84
                assert counts["steps",True]==(14 if width==2 else 15)
                assert not any("::checksum_" in n for n,k,x,y in changes)
                assert not any(n.startswith("cairo_level_tests::") and y>x and k!="holes"
                               for n,k,x,y in changes)
                assert all(rows[0]["vm"][n]==v for n,v in control["samples"][0]["vm"].items())
                assert ("cases::cases::distinct_2048","steps",40982,
                        31772 if width==2 else 27164) in changes
            else:
                assert counts["steps",True]==8 and counts["steps",False]==81
            print(name,count,counts)
            for row in rows[:2]:
                print(row["level"],row["statements"])
                for prefix in ("cases::","cairo_level_tests::","core::"):
                    values=[v for n,v in row["vm"].items() if n.startswith(prefix)]
                    if values:
                        print(prefix,len(values),*[sum(r.get(k,0) for r in values)
                            for k in ("steps","gas","builtin.range_check_builtin","holes")])
            for n,k,x,y in changes:
                if y>x:
                    print(name,"increase",n,k,x,y)


if __name__=="__main__":
    main()
