"""Independent library-only replay. Compiler binaries must be identical."""
import argparse
import sys

from cases import HERE,source
import contracts
import full
sys.path.insert(0,str(HERE.parent/"bytestream"))
import checks
import emit

B="5548d5c042df06c10d34b6b8baf169a8be3a14da"
RC="builtin.range_check_builtin"


def layout():
    lines=[]
    for key in ("before","after"):
        text=(HERE/f"stream_{key}.sierra").read_text()
        def line(prefix):
            found=[s for s in text.splitlines() if s.startswith(prefix)]
            assert len(found)==1
            return found[0]
        span="core::array::Span::<core::bytes_31::bytes31>"
        it="core::array::SpanIter::<core::bytes_31::bytes31>"
        chunk="core::byte_array::ShortString"
        byte="core::byte_array::"
        # Array is a pair of pointers. Snapshot has the same size. Each
        # short word has two one-cell fields, even after the type change.
        assert f"Struct<ut@{span}, Snapshot<Array<bytes31>>>" in line("type "+span+" =")
        assert f"Struct<ut@{it}, {span}>" in line("type "+it+" =")
        second="felt252" if key=="after" else "BoundedInt<0, 31>"
        assert f"Struct<ut@{chunk}, felt252, {second}>" in line("type "+chunk+" =")
        assert f", {it}, {chunk}, {chunk}>" in line("type "+byte+"ByteSpanIter =")
        lines.append([line("type "+byte+name+" =") for name in ("ByteArray","ByteSpan","ByteSpanIter")])
        if key=="after":
            assert "bytes31" in line(byte+"full_word@F5(")
            assert "core::array::SpanPartialEq::<core::bytes_31::bytes31," in text
    assert lines[0]==lines[1]


def review(rebuild=False):
    runs,changes=checks.paired(HERE,source())
    pins=runs["revisions"]
    assert pins["A"]["binary"]==pins["B"]["binary"]
    assert checks.stats("bytes",changes)=={RC:(206,0),"gas":(214,1),"steps":(204,10),"holes":(210,4)}
    assert all("first_" in n for n,k,x,y in changes if k=="steps" and x<y)
    assert ("cases::cases::invalid_range","gas",8950,24410) in changes
    assert ("cases::cases::sum_96","steps",10093,4596) in changes
    app,core=checks.broad(HERE,pins,B)
    assert checks.stats("language",app)=={RC:(3,1),"gas":(5,0),"steps":(4,1),"holes":(5,0)}
    assert checks.stats("core",core)=={RC:(12,0),"gas":(13,0),"steps":(13,0),"holes":(11,2)}
    assert ["core::test::byte_array_test::test_span_equality","steps",24429,2498] in core
    sizes=checks.artifacts(HERE,pins,dict(stream=(1686,2449)),emit.corelib,rebuild)
    for f in ("cc","sc"):
        assert sizes["before"][f]==sizes["after"][f]
    layout()
    abi,changes=checks.paired(HERE,contracts.source(),"abi-",True)
    assert pins==abi["revisions"]
    assert checks.stats("contract",changes)=={RC:(66,0),"gas":(60,21),"steps":(60,21),"holes":(60,21)}
    a,b=map(abi["classes"].get,"AB")
    for field in ("abi","selectors","tool"):
        assert a[field]==b[field]
    assert len(a["selectors"]["EXTERNAL"])==2 and (a["words"],b["words"])==(1233,1519)
    for case,x,y in (("equal_3100",610998,7466),("tail_3100",610932,7454),
                     ("head_3100",5770,5573),("middle_3100",308470,6523),
                     ("inspect_96",10532,5043),("equal_96",19298,575)):
        assert ("contract::contract::"+case,"steps",x,y) in changes
    if rebuild:
        assert contracts.measure("elisionrun/bytechunks")==abi
    full.prove(checks.lean)


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    parser=argparse.ArgumentParser()
    parser.add_argument("--rebuild",action="store_true")
    review(parser.parse_args().rebuild)
