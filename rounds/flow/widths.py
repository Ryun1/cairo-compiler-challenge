"""Compiler and VM checks for dominated casts to different unsigned targets."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from measure import HERE, WORK, ENV, PROJECT, digest, host, parse, revision, verify


def generate():
    code = []
    tests = 0
    for source in [32,64,128]:
        for a in [8,16,32,64]:
            for b in [8,16,32,64]:
                if max(a,b) >= source or a == b:
                    continue
                ident = f"pair_{source}_{a}_{b}"
                code.append(f"""
#[inline(never)]
fn {ident}(a: u{source}) -> (Option<u{a}>, Option<u{b}>) {{
    let first: Option<u{a}> = a.try_into();
    match first {{
        Some(value) => (Some(value), a.try_into()),
        None => (None, a.try_into()),
    }}
}}
""")
                def option(n,k):
                    return f"Some({n})" if n < 2**k else "None"
                for suffix, values in [("both", [0, 2**min(a,b)-1]),
                                       ("one",[2**min(a,b),2**max(a,b)-1]),
                                       ("neither",[2**max(a,b),2**source-1])]:
                    tests += 1
                    code.append(f"#[test]\nfn {ident}_{suffix}() {{")
                    for n in values:
                        code.append(f"    assert!({ident}({n}) == ({option(n,a)}, {option(n,b)}));")
                    code.append("}")
    code.append("""
#[inline(never)]
fn two_inputs(a: u128, b: u128) -> (Option<u8>, Option<u16>) {
    let first: Option<u8> = a.try_into();
    match first {
        Some(value) => (Some(value), b.try_into()),
        None => (None, b.try_into()),
    }
}
#[test]
fn distinct_inputs() {
    assert!(two_inputs(1, 65536) == (Some(1), None));
    assert!(two_inputs(256, 3) == (None, Some(3)));
}

#[inline(never)]
fn separate(x: u128, enabled: bool) -> (Option<u8>, Option<u32>) {
    let compact: Option<u8> = if enabled { x.try_into() } else { None };
    (compact, x.try_into())
}
#[test]
fn rejoined() {
    assert!(separate(10, false) == (None, Some(10)));
    assert!(separate(10, true) == (Some(10), Some(10)));
    assert!(separate(256, true) == (None, Some(256)));
    assert!(separate(4294967296, false) == (None, None));
}
""")
    return "\n".join(code), tests+2


def review(data):
    source, count = generate()
    if data["source"] != hashlib.sha256(source.encode()).hexdigest():
        raise ValueError("Changed source")
    if data["guards"] != digest(HERE/"guards.cairo"):
        raise ValueError("Changed guards")
    proof = subprocess.check_output(["lean","-DwarningAsError=true",HERE/"Refine.lean"],text=True)
    if proof != data["proof"] or "sorryAx" in proof:
        raise ValueError("Proof mismatch")
    if any(len(s["vm"]) != count+5+87 for s in data["samples"]):
        raise ValueError("Wrong suite")
    changes = verify(data)
    names = {n for n,k,x,y in changes}
    regressions = {n for n,k,x,y in changes if x<y}
    print(count, "width probes",len(names-regressions),"improved",len(regressions),"regressed")
    for row in changes:
        if not row[0].startswith("widths::") or row[2]<row[3]:
            print(*row)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Use a new path")
    trees = {"A":WORK/"meet","B":WORK/"refine"}
    tools = {a:p/"target/release/cairo-test" for a,p in trees.items()}
    def pins():
        return {a:dict(**revision(t),binary=digest(tools[a])) for a,t in trees.items()}
    initial = pins()
    source, count = generate()
    samples = []
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        path = Path(tmp)/"widths.cairo"
        path.write_text(source)
        for arm in "ABBA":
            vm = {}
            for n,flags in [(count,["-s",path]), (5,["-s", HERE/"guards.cairo"]), (87,["--starknet",PROJECT])]:
                out = subprocess.check_output([tools[arm],"--print-resource-usage",*flags],
                                              env=ENV,cwd=trees[arm],text=True)
                vm.update(parse(out,n))
            samples.append(dict(arm=arm,vm=vm))
    if initial != pins():
        raise ValueError("Build changed")
    data = dict(machine=host(), revisions=initial,samples=samples, guards=digest(HERE/"guards.cairo"),
                source=hashlib.sha256(source.encode()).hexdigest(),
                proof=subprocess.check_output(["lean","-DwarningAsError=true",HERE/"Refine.lean"],text=True))
    with args.output.open("x") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")
    review(data)


if __name__ == "__main__":
    main()
