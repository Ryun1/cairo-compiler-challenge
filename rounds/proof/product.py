"""Check product certificates, compiled byte packing and partial narrowing."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import subprocess
import tempfile

from run import HERE, WORK, ENV, digest, host, parse, revision, verify


def source():
    rng = random.Random(8852)
    out = ["use core::num::traits::{CheckedMul, WideMul};", "#[inline(never)]", (HERE/"pack.cairo").read_text(),
           "#[test]\nfn packed_bytes() {"]
    for x,y in [(0,0),(255,255),(255,0),(0,255),(1,2),(128,127)]:
        out.append(f"    assert!(pack({x},{y}) == {256*x+y});")
    out.append("}")
    for bits in [8,16,32,64]:
        width = bits*2
        max_word = 2**bits-1
        out.append(f"""
#[inline(never)]
fn shared_{bits}(a: u{bits}, b: u{bits}) -> (u{width}, Option<u{bits}>) {{
    let p = a.wide_mul(b);
    (p,p.try_into())
}}
#[test]
fn shared_partial_{bits}() {{""")
        pairs = [(a,b) for a in (0,1,2,max_word-1,max_word) for b in (0,1,2,max_word-1,max_word)]
        pairs.extend((rng.randrange(max_word+1),rng.randrange(max_word+1)) for _ in range(12))
        for a,b in pairs:
            value = a*b
            narrowed = f"Some({value})" if value <= max_word else "None"
            out.append(f"    assert!(shared_{bits}({a},{b}) == ({value},{narrowed}));")
        out.append("}")
        if bits==64:
            continue
        out.append(f"""
#[inline(never)]
fn fused_{bits}(a: u{bits}, b: u{bits}) -> (u{width*2},Option<u{width}>,u{width}) {{
    let x: u{width} = a.into();
    let y: u{width} = b.into();
    let wide = x.wide_mul(y);
    (wide,wide.try_into(),x*y+x)
}}
#[test]
fn preserved_wide_{bits}() {{""")
        for a,b in pairs:
            out.append(f"    assert!(fused_{bits}({a},{b}) == ({a*b},Some({a*b}),{a*b+a}));")
        out.append("}")
    out.append("""
#[inline(never)]
fn overflow(a: u32,b: u32) -> Option<u32> { a.checked_mul(b) }
#[test]
fn must_fail() {
    assert!(overflow(0xffffffff,2)==None);
    assert!(overflow(0xffffffff,1)==Some(0xffffffff));
}
""")
    return "\n".join(out)+"\n"


def inputs():
    return {n:digest(HERE/n) for n in ["Arithmetic.lean","Product.lean","product.py","pack.cairo"]}


def proof(lines):
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder)/"Check.lean"
        def check(program):
            file.write_text((HERE/"Arithmetic.lean").read_text()+(HERE/"Product.lean").read_text()+
                            "\n#guard Checked.renderedPack 256 == "+json.dumps(program)+"\n")
            return subprocess.run(["lean","-DwarningAsError=true",file],text=True,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=30)
        result = check(lines)
        if result.returncode or "sorryAx" in result.stdout:
            raise ValueError(result.stdout)
        for i,old,new in [(0,"256","257"),(4,"-3","-2")]:
            altered = lines.copy()
            altered[i] = altered[i].replace(old,new)
            bad = check(altered)
            if not bad.returncode or "error" not in bad.stdout or lines==altered:
                raise ValueError("Accepted altered instruction")
        return result.stdout


def review(data):
    if data["source"]!=hashlib.sha256(source().encode()).hexdigest() or data["inputs"]!=inputs():
        raise ValueError("Changed product sources")
    if data["proof"]!=proof(data["instructions"]):
        raise ValueError("Changed proof")
    if len(data["samples"][0]["vm"])!=source().count("#[test]"):
        raise ValueError("Missing product tests")
    print(source().count("assert!("),"product assertions")
    for row in verify(data):
        print(*row)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--candidate",default="proof")
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh path")
    trees = {"A":WORK/"refine","B":WORK/args.candidate}
    tools = {a:t/"target/release" for a,t in trees.items()}
    def pins():
        return {a:dict(**revision(t),tools={n:digest(tools[a]/n) for n in
             ["cairo-compile","sierra-compile","cairo-test"]}) for a,t in trees.items()}
    data = dict(machine=host(),inputs=inputs(),revisions=pins(),samples=[])
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        tmp = Path(folder)
        si,ca = tmp/"pack.sierra",tmp/"pack.casm"
        for cmd in [[tools["B"]/"cairo-compile","-s",HERE/"pack.cairo",si],
                    [tools["B"]/"sierra-compile",si,ca]]:
            subprocess.run(cmd,env=ENV,cwd=trees["B"],check=True)
        data["instructions"] = ca.read_text().splitlines()
        data["proof"] = proof(data["instructions"])
        file = tmp/"products.cairo"
        file.write_text(source())
        data["source"] = digest(file)
        for arm in "ABBA":
            out = subprocess.check_output([tools[arm]/"cairo-test","-s","--print-resource-usage",file],
                                          cwd=trees[arm],env=ENV,text=True,timeout=240)
            data["samples"].append(dict(arm=arm,vm=parse(out,source().count("#[test]"))))
    if pins()!=data["revisions"]:
        raise ValueError("Compiler changed")
    review(data)
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
