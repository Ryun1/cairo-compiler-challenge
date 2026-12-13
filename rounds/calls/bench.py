"""Compare dynamic input specializations on the same source and integer oracles."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
from measure import ENV, WORK, PROJECT, host, parse, digest, revision, verify

NAMES = ("recur", "changing", "body", "packet")


def source():
    chunks = ["#[inline(never)]\n"+(HERE/(name+".cairo")).read_text() for name in NAMES]
    chunks.append("""
#[inline(never)]
fn recorded(n: u32, a: u8, b: u16) -> Array<u32> {
    let mut log = array![];
    record(n, a.into(), b.into(), ref log);
    log
}
fn record(n: u32, a: u64, b: u64, ref log: Array<u32>) {
    if n != 0 {
        let width: u32 = (a + b).try_into().unwrap();
        log.append(width + n);
        record(n - 1, a, b, ref log);
        log.append(n);
    }
}
#[test]
fn effects() {
    assert!(recorded(5, 255, 65535) == array![65795,65794,65793,65792,65791,1,2,3,4,5]);
}
#[test]
#[should_panic(expected: ('u64_add Overflow',))]
fn accumulator_overflow() {
    recur(3,1,1,0xfffffffffffffffb);
}
#[test]
#[should_panic(expected: ('u64_add Overflow',))]
fn full_width_call() {
    fold(1,0xffffffffffffffff,1,0);
}
#[test]
fn preserves_wide() {
    assert!(fold(2,0xfffe0000,256,7) == 8589672967);
}
#[test]
fn changes_type() {
    assert!(changing(129,255,65535,0) == 8495166);
}
""")
    for func in ("body","recur"):
        for n in [0,1,2,64,256]:
            chunks.append(f"""#[test]
fn {func}_{n}() {{
    assert!({func}({n},255,65535,123) == {n*65790+123});
}}""")
    rng = random.Random(774)
    chunks.append("#[test]\nfn all_pairs() {")
    inputs = [[0]*4,[255,65535,255,65535],[0,1,2,3],[17,135,91,3]]
    for _ in range(28):
        inputs.append([rng.randrange(1<<width) for width in (8,16,8,16)])
    for row in inputs:
        result = tuple(a+b for i,a in enumerate(row) for b in row[i+1:])
        chunks.append(f"    assert!(packet{tuple(row)} == {result});")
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
    p.add_argument("--baseline",default="global")
    p.add_argument("--candidate",default="calls")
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
