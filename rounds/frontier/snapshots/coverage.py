"""Compare every reviewed fixture at the compiler and its test-only successor."""
from pathlib import Path
import subprocess
import tempfile
import re
import json
import hashlib

HERE=Path(__file__).resolve().parent
WORK=HERE.parents[2]/"workspace"
BASE="a34e53e08846f0c69c2657983905ac0af464baf0"
AFTER="34aa3759b01ea6d2b329b2b44b464a42fd48e723"
PROJECT=WORK/"profilefix"
STEM="crates/cairo-lang-starknet/test_data/libfuncs_coverage__libfuncs_coverage"
SNAP="crates/cairo-lang-sierra-generator/src/function_generator_test_data/snapshot"
PROF="crates/cairo-lang-runner/src/profiling_test_data/"
WEIGHTS={
    "major_test_cases":([140019,224,128,165,344],[140019,219,128,165,239]),
    "profiling":([2,4,15,64,1,1,1,12],[2,4,2,64,1,1,1,12])
}


def git(*args):
    return subprocess.check_output(["git",*args],cwd=PROJECT,text=True)


def both(name):
    return [git("show",pin+":"+name) for pin in (BASE,AFTER)]


def check():
    if not __debug__:
        raise ValueError("Enable assertions")
    assert git("rev-parse",AFTER+"^").strip()==BASE
    assert set(git("diff","--name-only",BASE,AFTER).splitlines())=={
        STEM+".sierra",STEM+".contract_class.json",SNAP,*(PROF+n for n in WEIGHTS)}
    for file,expected in WEIGHTS.items():
        src=[]
        for text,weights in zip(both(PROF+file),expected,strict=True):
            parts=text.split("//! > expected_profiling_info")
            src.append([parts[0]]+[part.partition("//! >")[2] for part in parts[1:]])
            for part,weight in zip(parts[1:],weights,strict=True):
                cairo=part.split("Weight by Cairo function:")[1].split("Weight by Sierra stack")[0]
                assert sum(map(int,re.findall(r"^  statement \d+: (\d+) ",part,re.M)))==weight
                assert sum(map(int,re.findall(r"^  function .*?: (\d+)$",cairo,re.M)))==weight
        assert src[0]==src[1]
        print(file,expected)
    x,y=both(SNAP)
    assert x.count("bounded_int_add<")==y.count("bounded_int_add<")+1
    for op in ("u32_overflowing_add(","bounded_int_trim_max<u32>("):
        assert x.count(op)==y.count(op)>0
    classes=list(map(json.loads,both(STEM+".contract_class.json")))
    a,b=classes
    assert set(a)==set(b) and {k for k in a if a[k]!=b[k]}=={"sierra_program","sierra_program_debug_info"}
    assert a["sierra_program"][:6]==b["sierra_program"][:6]
    assert [len(c["sierra_program"]) for c in classes]==[9148,9143]
    compiler=WORK/"frontier/target/release/sierra-compile"
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        ir=Path(d)/"coverage.sierra"
        casm=ir.with_suffix(".casm")
        outputs=[]
        for content in both(STEM+".sierra"):
            ir.write_text(content)
            subprocess.run([compiler,ir,casm],check=True)
            outputs.append(casm.read_bytes())
            casm.unlink()
    assert outputs[0]==outputs[1] and len(outputs[0])==563691
    print("identical textual CASM",hashlib.sha256(outputs[0]).hexdigest())


if __name__=="__main__":
    check()
