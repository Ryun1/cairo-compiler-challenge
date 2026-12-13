"""Capture all u128 runtime witnesses and their containing programs, with gas checking."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"translation"))
import capture
from capture import WORK, ENV, revision, digest, host

TEMP = WORK/"runtime128run"
BASE = WORK/"outputs"
TEST = WORK/"elisionrun/runtime"

CASES = {
    "divide": """pub fn divide(x: u128, y: NonZero<u128>) -> (u128, u128) {
    core::integer::u128_safe_divmod(x, y)
}
""",
    "chain": """pub fn chain(x: u128, y: NonZero<u128>, z: NonZero<u128>) -> (u128, u128, u128) {
    let (q, r) = core::integer::u128_safe_divmod(x, y);
    let (a, b) = core::integer::u128_safe_divmod(q, z);
    (a, b, r)
}
""",
    "guard": """pub fn guard(x: u128, d: u128) -> (u128, u128) { (x / d, x % d) }
""",
    "rate": """pub fn rate(x: u128, y: u128) -> u256 {
    let a: u256 = x.into();
    let b: u256 = y.into();
    a / b
}
""",
    "both": """pub fn both(x: u128, y: u128) -> (u256, u256) {
    let a: u256 = x.into();
    let b: u256 = y.into();
    (a / b, a % b)
}
""",
}


def pins(tree):
    release = tree / "target/release"
    return dict(**revision(tree), frontend=digest(release/"cairo-compile"),
                backend=digest(release/"sierra-compile"))


def collect_one(tree, root, tool, name):
    file = root/(name+".cairo")
    file.write_text(CASES[name])
    binary = tree/"target/release"
    sierra, asm = file.with_suffix(".sierra"), file.with_suffix(".casm")
    def run(*args):
        return subprocess.run(args, cwd=tree, env=ENV, check=True, text=True,
                              capture_output=True, timeout=120)
    run(binary/"cairo-compile", "-s", file, sierra)
    run(binary/"sierra-compile", sierra, asm)
    result = run(tool, sierra)
    words, hints, code = result.stdout.split("\n", 2)
    if code != asm.read_text():
        raise ValueError("CLI and extractor disagree")
    rows = []
    for line in result.stderr.splitlines():
        stmt, start, end, change, cells, selected = line.split("\t")
        rows.append(dict(stmt=int(stmt),start=int(start),end=int(end),delta=change,
                         cells=json.loads(cells),hints=selected))
    return dict(sierra=sierra.read_text(),words=json.loads(words),hints=hints,casm=code,sites=rows)


def sample(arm, group):
    counts = {name:len(r["sites"]) for name,r in group.items()}
    fingerprint = hashlib.sha256(json.dumps(group,sort_keys=True).encode()).hexdigest()
    return dict(arm=arm, counts=counts, sha256=fingerprint)


def series(trees):
    TEMP.mkdir(parents=True,exist_ok=True)
    def compiler_ids():
        return {k:pins(t) for k,t in trees.items()}
    data = dict(revisions=compiler_ids(),machine=host(),artifacts={},samples=[],
                sources={p:digest(HERE/p) for p in ("collect.py","assemble.rs","../translation/capture.py")},
                programs={},cases=CASES)
    with tempfile.TemporaryDirectory(dir=TEMP) as folder:
        root = Path(folder)
        # Reuse the Cargo fingerprint linker with the site-aware sidecar.
        with patch.object(capture, "HERE", HERE):
            for arm,t in trees.items():
                data["artifacts"][arm] = capture.link(t,root/arm)
        for arm in "ABBA":
            group = {c:collect_one(trees[arm],root,root/arm,c) for c in CASES}
            if data["programs"].setdefault(arm,group) != group:
                raise ValueError("Nondeterministic extraction")
            report = sample(arm,group)
            print(report,flush=True)
            data["samples"].append(report)
    if compiler_ids() != data["revisions"]:
        raise ValueError("Revisions changed during capture")
    return data


if __name__=="__main__":
    out = Path(sys.argv[1])
    if out.exists():
        raise ValueError("Use fresh output path")
    receipt = series({"A":BASE, "B":TEST})
    with out.open("x") as stream:
        json.dump(receipt,stream,sort_keys=True,indent=2)
        stream.write("\n")
