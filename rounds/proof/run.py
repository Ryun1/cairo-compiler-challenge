"""Unsigned arithmetic oracles, full compiler and unchanged Starknet VM comparison."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "flow"))
from measure import ENV, WORK, PROJECT, host, parse, digest, revision, verify


def generate():
    rng = random.Random(81355)
    chunks = ["use core::num::traits::{CheckedAdd, CheckedSub, DivRem};"]
    for name in ("sum", "sub", "chain"):
        chunks.append("#[inline(never)]\n" + (HERE / f"{name}.cairo").read_text())
    chunks.append("""
#[test]
fn small_sum() { assert!(sum(255,255) == 510); assert!(sum(0,0) == 0); }
#[test]
fn constant_sub() { assert!(complement(65535) == 0); assert!(complement(0) == 65535); }
#[test]
fn chain_bounds() {
    assert!(chain(0,0,0) == 20000);
    assert!(chain(255,255,65535) == 86045);
}
#[inline(never)]
fn split_add(x: u64) -> u32 {
    let (q,r) = DivRem::div_rem(x, 65536);
    let (_,digit) = DivRem::div_rem(q, 65536);
    (r + digit).try_into().unwrap()
}
#[test]
fn digits() {
    assert!(split_add(0) == 0);
    assert!(split_add(0xffffffffffffffff) == 131070);
}
#[inline(never)]
fn joined(wide: u64, narrow: u8, flag: bool) -> Option<u64> {
    let x = if flag { wide } else { narrow.into() };
    x.checked_add(300)
}
#[test]
fn join_control() {
    assert!(joined(0xffffffffffffffff, 255, true) == None);
    assert!(joined(0xffffffffffffffff, 255, false) == Some(555));
}
""")
    for bits, dest in [(8,16),(16,32),(32,64),(64,128)]:
        top = 2**bits - 1
        limit = 2**dest - 1
        chunks.append(f"""
#[inline(never)]
fn arithmetic_{bits}(x: u{bits}, y: u{bits}) -> (u{dest}, u{dest}, Option<u{bits}>, Option<u{dest}>, Option<u{dest}>) {{
    let a: u{dest} = x.into();
    let b: u{dest} = y.into();
    let total = a + b;
    let inv = {top} - a;
    (total, inv, total.try_into(), a.checked_sub(b), a.checked_add({limit-1}))
}}
#[test]
fn boundary_{bits}() {{""")
        values = [0,1,2,top-1,top]
        pairs = [(x,y) for x in values for y in values]
        pairs += [(rng.randrange(top+1),rng.randrange(top+1)) for _ in range(32)]
        def option(x, maximum):
            return f"Some({x})" if 0 <= x <= maximum else "None"
        for x,y in pairs:
            result = f"({x+y},{top-x},{option(x+y,top)},{option(x-y,limit)},{option(x+limit-1,limit)})"
            chunks.append(f"    assert!(arithmetic_{bits}({x},{y}) == {result});")
        chunks.append("}")
    return "\n".join(chunks)+"\n"


def review(data):
    code = generate()
    if data["source"] != hashlib.sha256(code.encode()).hexdigest():
        raise ValueError("Oracle changed")
    changes = verify(data)
    if len(data["samples"][0]["vm"]) != code.count("#[test]") + 87:
        raise ValueError("Incomplete tests")
    print(code.count("assert!("), "generated assertions")
    for change in changes:
        print(*change)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--candidate", default="proof")
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Use a new receipt")
    trees = {"A": WORK / "refine", "B": WORK / args.candidate}
    tools = {k:v/"target/release/cairo-test" for k,v in trees.items()}
    def pins():
        return {k:dict(**revision(t),binary=digest(tools[k])) for k,t in trees.items()}
    data = dict(machine=host(),revisions=pins(),samples=[])
    with tempfile.TemporaryDirectory(dir=WORK) as temp:
        src = Path(temp)/"arithmetic.cairo"
        src.write_text(generate())
        data["source"] = digest(src)
        for arm in "ABBA":
            vm = {}
            for count, params in [(generate().count("#[test]"), ["-s",src]), (87,["--starknet",PROJECT])]:
                out = subprocess.check_output([tools[arm],"--print-resource-usage",*params],
                                              text=True,env=ENV,cwd=trees[arm],timeout=300)
                vm.update(parse(out,count))
            data["samples"].append(dict(arm=arm,vm=vm))
    if pins()!=data["revisions"]:
        raise ValueError("Input changed")
    review(data)
    with args.output.open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")


if __name__ == "__main__":
    main()
