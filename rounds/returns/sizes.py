"""Measure helper reachability and duplication in standalone Starknet contract classes."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from bench_returns import HERE, WORK, ENV, digest, host, revision


def contracts():
    cases = [
        ("direct", "widen", "a:u16", "a", "u32", "u64"),
        ("choice", "pick", "a:u8,b:u16,flag:bool", "a,b,flag", "u32", "u64"),
        ("chain", "stage", "a:u8,b:u16", "a,b", "u32", "felt252"),
        ("shared", "encode", "a:u32,b:u32", "a,b", "(felt252,u64)", "felt252"),
        ("full", "as_field", "a:u128,b:u16,flag:bool", "a,b,flag", "u128", "felt252"),
    ]
    for name, helper, params, args, narrow, wide in cases:
        code = (HERE/(name+".cairo")).read_text()
        for mode in ("narrow","wide","both"):
            methods = []
            if mode != "wide":
                methods.append(f"fn narrow(self:@ContractState,{params})->{narrow} {{ {name}({args}) }}")
            if mode != "narrow":
                methods.append(f"fn wide(self:@ContractState,{params})->{wide} {{ {helper}({args}) }}")
            entries = "\n".join("#[external(v0)]\n"+m for m in methods)
            yield name+"_"+mode,"""#[starknet::contract]
mod Widths {
    #[storage]
    struct Storage {}
"""+code+entries+"\n}\n"


def sources():
    return dict(contracts())


def review(data):
    if data["sources"]!=sources() or data["runner"]!=digest(Path(__file__)):
        raise ValueError("Inputs changed")
    a,b,c,d = data["samples"]
    if a!=d or b!=c or a["arm"]!="A" or b["arm"]!="B":
        raise ValueError("Unstable classes")
    for case in sources():
        x,y = a[case],b[case]
        if x["unsupported"] or y["unsupported"] or not x["abi"] or x["abi"]!=y["abi"]:
            raise ValueError(case)
        selectors = lambda row: {k:[e["selector"] for e in es] for k,es in row["entries"].items()}
        if selectors(x)!=selectors(y) or len(selectors(x)["EXTERNAL"])!=(2 if case.endswith("both") else 1):
            raise ValueError(case)
        print(case,"Sierra",x["sierra"],y["sierra"],"CASM",x["bytecode"],y["bytecode"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    trees = {"A":WORK/"aggregate","B":WORK/"returns"}
    tools = {k:WORK/(t.name+"-classes") for k,t in trees.items()}
    def pins():
        return {k:dict(**revision(t),driver=digest(tools[k])) for k,t in trees.items()}
    data = dict(machine=host(),revisions=pins(),runner=digest(Path(__file__)),
                sources=sources(),samples=[])
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        (root/"cairo_project.toml").write_text('[crate_roots]\nwidths = "."\n[config.global]\nedition = "2024_07"\n')
        for arm in "ABBA":
            row = dict(arm=arm)
            for name,code in data["sources"].items():
                (root/"lib.cairo").write_text(code)
                row[name] = json.loads(subprocess.check_output([tools[arm],name,root],
                                      cwd=trees[arm],env=ENV,timeout=120))
            data["samples"].append(row)
    if pins()!=data["revisions"]:
        raise ValueError("Changed tools")
    review(data)
    with args.output.open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")


if __name__=="__main__":
    main()
