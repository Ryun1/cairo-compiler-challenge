"""Compare identical Cairo sources with checks computed by Python integers."""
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


def source():
    chunks = ["use core::num::traits::CheckedAdd;"]
    for name in ["select","nested","risk"]:
        code = (HERE / (name+".cairo")).read_text()
        chunks.append("#[inline(never)]\n"+code[code.index("pub fn "):])
    chunks.append("""
#[inline(never)]
fn subtract(f: bool, a: u8, b: u16) -> u32 {
    let x: u64 = if f { a.into() } else { b.into() };
    (65535 - x).try_into().unwrap()
}
#[inline(never)]
fn pair(f: bool, a: u8, b: u16) -> (u64,u64,u32) {
    let (x,y): (u64,u64) = if f { (a.into(),b.into()) } else { (b.into(),a.into()) };
    (x,y,(x+y).try_into().unwrap())
}
#[inline(never)]
fn guarded(f: bool, a: u8, b: u16) -> Option<u16> {
    let x: u64 = if f { a.into() } else { b.into() };
    (x + 513).try_into()
}
#[inline(never)]
fn loop_total(a: u8, b: u16) -> u64 {
    let mut total: u64 = 0;
    for i in 0..128_u32 {
        let x: u64 = if i < 64 { a.into() } else { b.into() };
        total += x + 513;
    };
    total
}
#[test]
fn loop_body() {
    assert!(loop_total(255,65535) == 4276224);
}
#[test]
fn wide_branch() {
    assert!(risk(true,255,0xffffffffffffffff) == Some(768));
    assert!(risk(false,255,0xffffffffffffffff) == None);
    assert!(risk(false,0,0xfffffffffffffdfe) == Some(0xffffffffffffffff));
    assert!(risk(false,0,0xfffffffffffffdff) == None);
}
""")
    rng = random.Random(3369)
    pairs = [(a,b) for a in [0,255] for b in [0,255,65022,65023,65535]]
    pairs.extend((rng.randrange(256),rng.randrange(65536)) for _ in range(10))
    for op in ("select","nested","guarded","subtract","pair"):
        chunks.append(f"#[test]\nfn case_{op}() {{")
        for a,b in pairs:
            for flag,x,y in [("true",a,b),("false",b,a)]:
                if op=="nested":
                    for other,z in [("true",x),("false",80000)]:
                        chunks.append(f"    assert!(nested({flag},{other},{a},{b}) == ({x},{z+17}));")
                    continue
                results = dict(select=x+513, guarded=f"Some({x+513})" if x+513<65536 else "None",
                               subtract=65535-x,pair=f"({x},{y},{x+y})")
                chunks.append(f"    assert!({op}({flag},{a},{b}) == {results[op]});")
        chunks.append("}")
    return "\n".join(chunks)+"\n"


def review(data):
    code = source()
    if data["source"] != hashlib.sha256(code.encode()).hexdigest():
        raise ValueError("Changed generator")
    count = code.count("#[test]") + (87 if data["application"] else 0)
    if len(data["samples"][0]["vm"]) != count:
        raise ValueError("Incomplete comparison")
    print(count,"tests",code.count("assert!("),"generated assertions")
    for row in verify(data):
        print(*row)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--baseline",default="proof")
    p.add_argument("--candidate",default="global")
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
