"""Full-width checked balances and the compiler's unmodified ERC20 contract."""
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

ERC20 = PROJECT + "/contracts/erc20.cairo"


def source(tree):
    word = 2**128
    rng = random.Random(0x20CC)
    code = [(tree/ERC20).read_text(), (HERE/"contract_test.cairo").read_text(),
            "#[inline(never)]", (HERE/"move.cairo").read_text(), (HERE/"checks.cairo").read_text(),
            "#[test]\nfn independent_amounts() {"]
    cases = [(0,0,0), (word,word-1,1), (word+1,1,word), (word**2-1,0,word**2-1),
             (2*word,word,word-1), (word-1,word-1,word-1)]
    for _ in range(24):
        x = rng.randrange(word**2)
        y = rng.randrange(word**2)
        a = rng.randrange(min(x,word**2-1-y)+1)
        cases.append((x,y,a))
    for x,y,a in cases:
        code.append(f"    assert!(move_balances({x},{y},{a}) == ({x-a},{y+a}));")
    code.append("}")
    return "\n".join(code)+"\n"


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--baseline",default="elisionrun/products")
    p.add_argument("--candidate",default="elisionrun/balances")
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh output path")
    trees = {"A":WORK/args.baseline,"B":WORK/args.candidate}
    tools = {a:t/"target/release/cairo-test" for a,t in trees.items()}
    code = source(trees["A"])
    if code != source(trees["B"]):
        raise ValueError("Different ERC20 sources")
    def pins():
        return {a:dict(**revision(t),binary=digest(tools[a])) for a,t in trees.items()}
    data = dict(machine=host(), revisions=pins(), source=sha(code),
                project=digest(HERE/"cairo_project.toml"),erc20=digest(trees["A"]/ERC20), samples=[])
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        file = Path(folder)/"lib.cairo"
        (Path(folder)/"cairo_project.toml").write_bytes((HERE/"cairo_project.toml").read_bytes())
        file.write_text(code)
        for arm in "ABBA":
            out = subprocess.check_output([tools[arm],"--print-resource-usage","--starknet",folder],
                                          cwd=trees[arm],env=ENV,text=True,timeout=300)
            data["samples"].append(dict(arm=arm,vm=parse(out,code.count("#[test]"))))
    if pins()!=data["revisions"]:
        raise ValueError("Compiler changed")
    for row in verify(data):
        print(*row)
    with args.output.open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")


if __name__=="__main__":
    main()
