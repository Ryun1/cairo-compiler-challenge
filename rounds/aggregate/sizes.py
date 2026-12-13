"""Measure helper reachability and duplication in standalone Starknet contract classes."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from bench_products import HERE, WORK, ENV, digest, host, revision


def contracts():
    for name,helper in [("nested","sums_nested"),("felt","sums_felt"),("recur","fold"),("changing",None)]:
        code = (HERE/(name+".cairo")).read_text()
        types = "(u32,u32,u32,u32,u32,u32)" if name in ("nested","felt") else "u64"
        for mode in (["narrow","wide","both"] if helper else ["narrow"]):
            methods = []
            if mode!="wide":
                if name in ("nested","felt"):
                    params = "a: u8, b: u16, c: u8, d: u16"
                    args = "a,b,c,d"
                else:
                    params = "n: u32, a: u8, b: u16, acc: u64"
                    args = "n,a,b,acc"
                methods.append(f"fn narrow(self: @ContractState, {params}) -> {types} {{ {name}({args}) }}")
            if mode!="narrow":
                if name in ("nested","felt"):
                    params = "a: u64, b: u64, c: u64, d: u64"
                    args = "Packet { lo:(a,b),hi:(c,d) }"
                    if name == "felt":
                        params = params.replace("u64","felt252")
                        args = "(a,b,c,d)"
                else:
                    params = "n: u32, a: u64, b: u64, acc: u64"
                    args = "n,(a,b),acc"
                methods.append(f"fn wide(self: @ContractState, {params}) -> {types} {{ {helper}({args}) }}")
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
    trees = {"A":WORK/"lift","B":WORK/"aggregate"}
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
