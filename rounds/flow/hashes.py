"""Use VM execution of a dynamic input as an oracle for constant hashes."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import subprocess
import tempfile

from measure import HERE, WORK, ENV, digest, host, parse, revision, verify
from campaign import PRIME

COUNT = 256


def source():
    rng = random.Random(8031)
    pairs = [(0,0),(1,0),(0,1),(-1,0),(0,-1),(-7,-3),(5,7),(7,5),
             (PRIME-1,PRIME-2),(2**248,2**250),(2**251,2**251-1),(PRIME//2,-1)]
    for _ in range(COUNT-len(pairs)):
        pairs.append((rng.randrange(-PRIME+1,PRIME),rng.randrange(-PRIME+1,PRIME)))
    code = ["""
#[inline(never)]
fn dynamic(a: felt252, b: felt252) -> felt252 {
    core::pedersen::pedersen(a,b)
}
fn pedersen(a: felt252,b: felt252) -> felt252 {
    a + b
}
#[test]
fn unrelated_function() {
    assert!(pedersen(2, 3)==5);
}
"""]
    for i,(x,y) in enumerate(pairs):
        code.append(f"""
#[test]
fn vector_{i}() {{
    assert!(dynamic({x},{y}) == core::pedersen::pedersen({x},{y}));
}}
""")
    return "\n".join(code)


def review(data):
    if data["source"]!=hashlib.sha256(source().encode()).hexdigest():
        raise ValueError("Changed vector generator")
    verify(data)
    for sample in data["samples"]:
        expected = 2 if sample["arm"]=="A" else 1
        if len(sample["vm"])!=COUNT+1:
            raise ValueError("Missing vectors")
        for i in range(COUNT):
            if sample["vm"][f"vectors::vectors::vector_{i}"].get("builtin.pedersen_builtin")!=expected:
                raise ValueError(f"Expected {expected} dynamic hashes in vector {i}")
    print(COUNT,"ordered pairs, observed runtime against folded values")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("--candidate",default="static")
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh path")
    trees = {"A":WORK/"shared","B":WORK/args.candidate}
    tools = {a:t/"target/release/cairo-test" for a,t in trees.items()}
    def pins():
        return {a:dict(**revision(t),binary=digest(tools[a])) for a,t in trees.items()}
    initial = pins()
    samples = []
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        f = Path(tmp)/"vectors.cairo"
        f.write_text(source())
        for arm in "ABBA":
            text = subprocess.check_output([tools[arm],"--print-resource-usage","-s",f],
                                          cwd=trees[arm],env=ENV,text=True)
            samples.append(dict(arm=arm,vm=parse(text,COUNT+1)))
        data = dict(machine=host(),source=digest(f),revisions=initial,samples=samples)
    if pins()!=initial:
        raise ValueError("Changed build")
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")
    review(data)


if __name__=="__main__":
    main()
