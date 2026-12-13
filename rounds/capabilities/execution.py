"""Execute generated arithmetic on independent host policies in ABBA order."""
import hashlib
import json
from pathlib import Path
import sys
import subprocess
import tempfile

from admission import OPTIONAL, SPLIT, HERE, WORK, ENV, digest, host, revision
sys.path.insert(0, str(HERE.parent/"partition"))
import partition
from measure import parse, verify

TREE = WORK/"capabilities"
DRIVER = WORK/"be-driver"
MODES = {"control":[], "directional":[SPLIT], "two_way":["downcast"],
         "checked":[*OPTIONAL], "no_widen":["upcast"]}


def source():
    code = [partition.source(), """
#[inline(never)]
fn scale(x: u8) -> u32 {
    let y: u32 = x.into();
    y * 3
}
#[inline(never)]
fn digits(x: u32) -> (u32, u32) {
    (x / 10, x % 10)
}
#[test]
fn numeric_batch() {"""]
    for x in range(0,256,4):
        code.append(f"    assert!(scale({x}) == {x*3});")
    for x in (0,1,8,9,10,11,99,100,123456789,2**32-1):
        code.append(f"    assert!(digits({x}) == ({x//10},{x%10}));")
    return "\n".join(code)+"\n}\n"


def pins():
    return dict(**revision(TREE),tool=digest(DRIVER),driver=digest(HERE/"driver.rs"),
                source=hashlib.sha256(source().encode()).hexdigest(),runner=digest(Path(__file__)))


def review(data):
    assert data["masks"]==MODES and data["pins"]["source"]==hashlib.sha256(source().encode()).hexdigest()
    control = data["runs"]["control"][0]
    for name in MODES:
        rows = data["runs"][name]
        changes = verify(dict(samples=rows))
        assert rows[0]==control and len(control["vm"])==source().count("#[test]")
        if name=="control":
            assert not changes and rows[0]["statements"]==rows[1]["statements"]
        print(name,len(changes),"changed counters")
        for case in ("shift_batch","numeric_batch","guarded_batch"):
            print(case,next(v for k,v in rows[1]["vm"].items() if k.endswith("::"+case)))


def main(out):
    if out.exists():
        raise ValueError("Use fresh path")
    data = dict(machine=host(),pins=pins(),runs={},masks=MODES)
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        src = Path(folder)/"examples.cairo"
        src.write_text(source())
        assert digest(src)==data["pins"]["source"]
        for name,denied in MODES.items():
            rows = []
            for arm in "ABBA":
                mask = ",".join(denied) if arm=="B" else ""
                raw = subprocess.check_output([DRIVER,mask,src],cwd=TREE,env=ENV,text=True,timeout=180)
                first,rest = raw.split("\n",1)
                assert first.startswith("statements ")
                rows.append(dict(arm=arm,statements=int(first.split()[1]),vm=parse(rest,source().count("#[test]"))))
            data["runs"][name]=rows
            print(name,flush=True)
    assert pins()==data["pins"]
    review(data)
    with out.open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write("\n")


if __name__=="__main__":
    main(Path(sys.argv[1]))
