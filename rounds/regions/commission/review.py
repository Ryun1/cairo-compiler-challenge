"""Cross-check internal helpers, the wrapper, exact assembly, controls and release pins."""
import fixtures
import entry
import paired
import stake
import translation

from fixtures import HERE


def load(name):
    return paired.loaded(HERE,name)


def main():
    neutral={"custom_guard","full_product","preserve_alternative","zero_divisor",
             "zero_rounding_first","zero_rounding_last"} | {
        f"{point}_{kind}_{width}_4" for point in ("retail","limit","cross","sample")
        for kind in ("floor","ceil") for width in fixtures.WIDTHS
    }
    revisions,machine=paired.check(HERE,stake.B,fixtures.source(),172,neutral,
                                  [(133,0),(134,0),(133,0),(27,72)])
    utility=load("stake")
    dispatch=load("entry")
    assert utility["revisions"]==dispatch["revisions"]
    assert utility["deps"]==dispatch["deps"]
    assert utility["machine"]==dispatch["machine"]==machine
    for arm in "AB":
        info=utility["revisions"][arm]
        paired.graph(info,revisions[arm])
        assert info["binary"]==revisions[arm]["binary"]
        assert utility["drivers"][arm]["libs"]==dispatch["drivers"][arm]["libs"]
    assert load("links")["classes"]["libs"].items()<=utility["drivers"]["B"]["libs"].items()
    stake.verify(utility)
    entry.review(dispatch)
    for a,b in zip(utility["runs"]["A"]["samples"],utility["runs"]["B"]["samples"],strict=True):
        if a["function"].endswith(stake.OTHER):
            assert a==b
        else:
            assert b["steps"]<a["steps"] and b["gas"]<a["gas"]
            assert b["builtins"]["range_check"]<a["builtins"]["range_check"]
    for a,b in zip(dispatch["runs"]["A"]["results"],dispatch["runs"]["B"]["results"],strict=True):
        assert b["gas"]<a["gas"] and b["holes"]<=a["holes"]
        if a["status"]=="ok":
            assert b["steps"]<a["steps"] and b["builtins"]["range_check"]<a["builtins"]["range_check"]
        else:
            assert b["steps"]==a["steps"] and b["builtins"]==a["builtins"]
    assert translation.receipt()==load("proof")


if __name__=="__main__":
    main()
