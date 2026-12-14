"""Compile both original files without modification. Disable only the fuzzing feature."""
from contextlib import contextmanager
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from fixtures import HERE,OZ,SHA,WORK,math
from measure import ENV,digest,host,parse,revision,verify

TESTS=OZ.parent/"tests/test_math.cairo"
TEST_SHA="a6cee235300834a55723389892dca97e0342b9ee87323882b27e86cdbe522c5f"
WARNINGS=["u512","u512_safe_div_rem_by_u256","OverflowingAdd"]


@contextmanager
def project():
    if digest(TESTS)!=TEST_SHA:
        raise ValueError("OpenZeppelin tests changed")
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        p=Path(folder)/"oz"
        p.mkdir()
        (p/"math.cairo").write_text(math())
        (p/"test_math.cairo").write_bytes(TESTS.read_bytes())
        (p/"lib.cairo").write_text("mod math;\nmod test_math;\n")
        (p/"cairo_project.toml").write_text('[crate_roots]\noz = "."\n[config.global]\nedition = "2024_07"\n')
        assert digest(p/"math.cairo")==SHA and digest(p/"test_math.cairo")==TEST_SHA
        yield p


def trial(name,p):
    t=WORK/name
    run=subprocess.run([t/"target/release/cairo-test","--allow-warnings","--print-resource-usage",p],
                       cwd=t,env=ENV,text=True,capture_output=True,timeout=240)
    if run.returncode:
        raise ValueError(run.stdout+run.stderr)
    warnings=re.findall(r"^warning\[E2100\]: Unused import: `oz::test_math::(\w+)`$",run.stderr,re.M)
    if warnings!=WARNINGS or run.stderr.count("warning")!=len(warnings):
        raise ValueError(run.stderr)
    return dict(vm=parse(run.stdout,6),warnings=warnings)


def run():
    trees=dict(A="pricescales",B="mixedmul")
    def pins():
        return {a:dict(**revision(WORK/t), binary=digest(WORK/t/"target/release/cairo-test"))
                for a,t in trees.items()}
    record=dict(sources=dict(math=SHA,tests=TEST_SHA,runner=digest(HERE/"oz.py")),
                revisions=pins(),machine=host(),trials=[])
    with project() as p:
        for second in ("A","B","B"):
            data=dict(samples=[])
            for arm in "ABBA":
                name=trees[second if arm=="B" else "A"]
                data["samples"].append(dict(arm=arm,**trial(name,p)))
            record["trials"].append(data)
    assert pins()==record["revisions"]
    review(record)
    return record


def review(data):
    assert data["sources"]==dict(math=SHA,tests=TEST_SHA,runner=digest(HERE/"oz.py"))
    control,one,two=data["trials"]
    assert not verify(control) and control["samples"][0]==one["samples"][0]
    assert one==two and all(s["warnings"]==WARNINGS for t in data["trials"] for s in t["samples"])
    changes=verify(one)
    for name,key,a,b in changes:
        print(name,key,a,b)
    return changes


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    data=run()
    with Path(sys.argv[1]).open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")
