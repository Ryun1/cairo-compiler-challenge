"""Exercise shared wide inputs, early consumers, path-specific bounds and literals."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import subprocess
import tempfile

from measure import ENV, HERE, WORK, digest, host, parse, revision, verify


def generate(seed, widths):
    rng = random.Random(seed)
    code = ["""
#[inline(never)]
fn observe(ref log: u128, value: u128) -> u128 {
    log = value;
    value
}
"""]
    for bits in widths:
        name = f"select_{bits}"
        top = (1<<bits)-1
        x = rng.randrange(256)
        y = rng.randint(0,top)
        code.append(f"""
#[inline(never)]
fn {name}(a: u8, b: u{bits}, flag: bool, ref log: u128) -> (u128, Option<u{bits}>) {{
    let raw: u128 = if flag {{ a.into() }} else {{ b.into() }};
    let observed = observe(ref log, raw);
    (observed,raw.try_into())
}}

#[inline(never)]
fn nested_{bits}(a: u8,b: u{bits}, flag: bool, special: bool) -> (u128,u128,Option<u{bits}>) {{
    let x: u128 = if flag {{a.into()}} else {{b.into()}};
    let raw = if special {{ {top} }} else {{ x }};
    (x,raw,raw.try_into())
}}

#[inline(never)]
fn unbounded_{bits}(x: u128, a: u{bits}, flag: bool) -> (u128, Option<u{bits}>) {{
    let raw = if flag {{a.into()}} else {{x}};
    (raw,raw.try_into())
}}

#[inline(never)]
fn too_large_{bits}(a: u{bits}, flag: bool) -> (u128,Option<u{bits}>) {{
    let raw: u128 = if flag {{a.into()}} else {{ {top+1} }};
    (raw,raw.try_into())
}}

#[test]
fn observe_{bits}() {{
    let mut log = 0;
    assert!({name}({x},{y},true,ref log) == ({x},Some({x})));
    assert!(log == {x});
    assert!({name}(0,{top},false,ref log) == ({top},Some({top})));
    assert!(log == {top});
    assert!({name}(0,0,false,ref log) == (0,Some(0)));
    assert!(log == 0);
}}
#[test]
fn join_{bits}() {{
    assert!(nested_{bits}({x},{y},true,true) == ({x},{top},Some({top})));
    assert!(nested_{bits}({x},{y},true,false) == ({x},{x},Some({x})));
    assert!(nested_{bits}({x},{y},false,true) == ({y},{top},Some({top})));
    assert!(nested_{bits}({x},{y},false,false) == ({y},{y},Some({y})));
}}
#[test]
fn fail_{bits}() {{
    assert!(unbounded_{bits}({top+1},{y},false) == ({top+1},None));
    assert!(unbounded_{bits}({top+1},{y},true) == ({y},Some({y})));
    assert!(too_large_{bits}({y},false) == ({top+1},None));
    assert!(too_large_{bits}({y},true) == ({y},Some({y})));
}}
""")
    return "\n".join(code)


def source():
    return generate(0,[8,16,32,64])


def proof():
    out = subprocess.check_output(["lean","-DwarningAsError=true",HERE/"Shared.lean"],text=True)
    if "sorryAx" in out:
        raise ValueError("Unproved rule")
    return out


def review(data):
    if data["source"]!=hashlib.sha256(source().encode()).hexdigest() or data["proof"]!=proof():
        raise ValueError("Changed inputs")
    if any(len(s["vm"])!=12 for s in data["samples"]):
        raise ValueError("Missing test")
    for delta in verify(data):
        print(*delta)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Choose fresh path")
    trees = {"A":WORK/"names","B":WORK/"shared"}
    tools = {a:t/"target/release/cairo-test" for a,t in trees.items()}
    def pins():
        return {a:dict(**revision(t),binary=digest(tools[a])) for a,t in trees.items()}
    initial = pins()
    samples = []
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        f = Path(tmp)/"shared.cairo"
        f.write_text(source())
        for arm in "ABBA":
            out = subprocess.check_output([tools[arm],"--print-resource-usage","-s",f],
                                          cwd=trees[arm],env=ENV,text=True)
            samples.append(dict(arm=arm,vm=parse(out,12)))
        data = dict(machine=host(),revisions=initial,source=digest(f),proof=proof(),samples=samples)
    if pins()!=initial:
        raise ValueError("Compiler changed")
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")
    review(data)


if __name__=="__main__":
    main()
