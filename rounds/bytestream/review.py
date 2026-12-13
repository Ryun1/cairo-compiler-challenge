"""Review the compiler-only two-source queue and byte-loop experiment."""
import argparse
from cases import HERE,source
import checks
import emit
import bytecode

B="560b627248f22fff3c6da423e5c24b57b97bbc4f"


def review(rebuild=False):
    run,changes=checks.paired(HERE,source())
    assert checks.stats("loops",changes)=={"steps":(79,0),"gas":(79,0),"holes":(60,0)}
    assert not any("map_" in n or "transformed" in n for n,k,x,y in changes)
    assert ("cases::cases::both_96_96","steps",8044,6984) in changes
    assert ("cases::cases::both_96_96","holes",865,1) in changes
    assert ("cases::cases::both_96_0","steps",3628,2952) in changes
    pins=run["revisions"]
    app,core=checks.broad(HERE,pins,B)
    assert checks.stats("broad",app)==checks.stats("core",core)=={"steps":(4,0),"gas":(4,0)}
    assert all(n.startswith("cases::cases::checksum_") for n,k,x,y in app)
    assert ("cases::cases::checksum_96","steps",10093,9034) in app
    assert all("byte_span" in n for n,k,x,y in core)
    checks.artifacts(HERE,pins,dict(queued=(192,221),checksum=(713,740)),emit.collect,rebuild)
    for arm,count in (("before",1),("after",2)):
        s=(HERE/f"queued_{arm}.sierra").read_text()
        assert s.count("\nu64_overflowing_add(")==count and s.count("\nwithdraw_gas(")==1
    bytecode.check()
    checks.lean(HERE/"Tail.lean",2)


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    parser=argparse.ArgumentParser()
    parser.add_argument("--rebuild",action="store_true")
    review(parser.parse_args().rebuild)
