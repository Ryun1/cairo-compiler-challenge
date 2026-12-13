"""Measure changing unsigned loop inputs, guard boundaries, and effect order."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
from measure import ENV, WORK, PROJECT, host, parse, digest, revision, verify

NAMES = ("walk","reverse","step","join","boundary")


def source():
    chunks = ["#[inline(never)]\n"+(HERE/(name+".cairo")).read_text() for name in NAMES]
    chunks.append("""
#[inline(never)]
fn log(mut i: u32) -> Array<u32> {
    let mut out = array![];
    while i < 1000 {
        out.append(i + 1);
        out.append(i);
        i += 1;
    };
    out
}
#[test]
fn effects() {
    assert!(log(997) == array![998,997,999,998,1000,999]);
}
#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn accumulator_overflow() {
    walk(997,0xffffffff);
}
#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn join_overflow() {
    join(0xffffffff);
}
#[inline(never)]
fn too_far(i: u8) -> u8 {
    if i < 250 { i + 7 } else { i }
}
#[test]
#[should_panic(expected: ('u8_add Overflow',))]
fn overflow_in_body() {
    too_far(249);
}
#[inline(never)]
fn cast(i: u32) -> Option<u8> {
    if i < 256 { i.try_into() } else { None }
}
#[test]
fn cast_edges() {
    assert!(cast(0) == Some(0));
    assert!(cast(255) == Some(255));
    assert!(cast(256) == None);
    assert!(cast(0xffffffff) == None);
}
""")
    for name,delta in (("walk",-1),("reverse",1)):
        for n in [0,1,2,64,256,1000]:
            start = 1000 + delta*n
            acc = 123 + sum(i*(2 if delta<0 else 1) for i in range(start,1000,-delta))
            chunks.append(f"""#[test]
fn {name}_{n}() {{
    assert!({name}({start},123) == {acc});
}}""")
    chunks.append("#[test]\nfn boundaries() {")
    for i in (0,1,998,999,1000,1001,2**32-1):
        chunks.append(f"    assert!(step({i}) == {i+(i<1000)});")
        if i + 2 < 2**32:
            chunks.append(f"    assert!(join({i}) == {i+(i+1 if i<1000 else 2)});")
    for i in (0,1,2**127,2**128-2,2**128-1):
        chunks.append(f"    assert!(boundary({i}) == {min(i+1,2**128-1)});")
    chunks.append("}")
    return "\n".join(chunks)+"\n"


def review(data):
    code = source()
    if data["source"] != hashlib.sha256(code.encode()).hexdigest():
        raise ValueError("Changed cases")
    count = code.count("#[test]") + (87 if data["application"] else 0)
    if len(data["samples"][0]["vm"]) != count:
        raise ValueError("Incomplete run")
    for row in verify(data):
        print(*row)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--baseline",default="policy")
    p.add_argument("--candidate",default="induction")
    p.add_argument("--application",action="store_true")
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh path")
    trees = {"A":WORK/args.baseline,"B":WORK/args.candidate}
    tools = {a:t/"target/release/cairo-test" for a,t in trees.items()}
    def pins():
        return {a:dict(**revision(t),binary=digest(tools[a])) for a,t in trees.items()}
    data = dict(machine=host(),revisions=pins(),samples=[],application=args.application)
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        file = Path(folder)/"cases.cairo"
        file.write_text(source())
        data["source"] = digest(file)
        cases = [(source().count("#[test]"),["-s",file])]
        if args.application:
            cases.append((87,["--starknet",PROJECT]))
        for arm in "ABBA":
            vm = {}
            for count,params in cases:
                out = subprocess.check_output([tools[arm],"--print-resource-usage",*params],
                                              cwd=trees[arm],env=ENV,text=True,timeout=300)
                vm.update(parse(out,count))
            data["samples"].append(dict(arm=arm,vm=vm))
    if pins()!=data["revisions"]:
        raise ValueError("Compiler changed")
    review(data)
    with args.output.open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")


if __name__=="__main__":
    main()
