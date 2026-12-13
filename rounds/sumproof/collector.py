"""Rebuild ordinary and promoted widening sums with fingerprint-linked sidecars."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

from math_review import HERE, PAIRS, TEMP, require

sys.path.insert(0,str(HERE.parent/"tailproof"))
import collect
from collect import WORK, ENV, digest, revision, host, capture

TREES = {"A":WORK/"tail","B":WORK/"reductions"}
COMMITS = {"A":"cf0b47df83f8ba246eb7a599fabd26fdb3973bf5",
           "B":"72a8101ef3e48c10fa4f0ab198434114f6610b33"}
SOURCES = ("collector.py","../tailproof/assemble.rs","../tailproof/frontend.rs",
           "../tailproof/collect.py","../translation/capture.py")
BUDGET = 256


def label(i,j):
    return f"sum{i}_{j}"


def sources():
    return {label(i,j): f"""pub fn total(input: Span<u{i}>, mut acc: u{j}) -> u{j} {{
    for v in input {{
        acc += (*v).into();
    }};
    acc
}}
""" for i,j in PAIRS}


def link(root,arm,tree):
    with patch.multiple(collect,TREE=tree,RELEASE=tree/"target/release"):
        deps = collect.frontend(root/("compile"+arm))
    with patch.object(capture,"HERE",collect.HERE):
        deps.update(capture.link(tree,root/("assemble"+arm)))
    return deps


def run(root,arm,name,text):
    tree = TREES[arm]
    def invoke(*command):
        return subprocess.run(command,cwd=tree,env=ENV,text=True,check=True,
                              capture_output=True,timeout=90)
    src = root/(name+".cairo")
    src.write_text(text)
    raw = invoke(root/("compile"+arm),str(BUDGET),src).stdout
    path = src.with_suffix(".sierra")
    path.write_text(raw)
    out = invoke(root/("assemble"+arm),path)
    record = collect.parse(raw,out.stdout,out.stderr)
    asm = path.with_suffix(".casm")
    invoke(tree/"target/release/sierra-compile",path,asm)
    require(record["casm"]==asm.read_text(),"standalone CASM mismatch")
    return record


def sample(arm,group):
    return dict(arm=arm,budget=BUDGET,sha256=collect.sample(arm,group)["sha256"])


def pins():
    result = {}
    for arm,t in TREES.items():
        r = revision(t)
        require(r["commit"]==COMMITS[arm],"compiler changed")
        result[arm] = dict(**r, frontend=digest(t/"target/release/cairo-compile"),
                           backend=digest(t/"target/release/sierra-compile"))
    return result


def series():
    TEMP.mkdir(parents=True,exist_ok=True)
    data = dict(revisions=pins(),machine=host(),cases=sources(),samples=[],programs={},
                sources={p:digest(HERE/p) for p in SOURCES})
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        root = Path(tmp)
        data["libraries"] = {k:link(root,k,v) for k,v in TREES.items()}
        for arm in "ABBA":
            group = {name:run(root,arm,name,text) for name,text in data["cases"].items()}
            require(data["programs"].setdefault(arm,group)==group,"unstable sample")
            receipt = sample(arm,group)
            data["samples"].append(receipt)
            print(receipt,flush=True)
    require(data["revisions"]==pins(),"compiler drift")
    return data


def encode(value,key=""):
    """Keep each statement on one line for inspection."""
    if isinstance(value,dict):
        return "{\n"+",\n".join(json.dumps(k)+": "+encode(value[k],k) for k in sorted(value))+"\n}"
    if key=="trace":
        return "[\n"+",\n".join(json.dumps(r,separators=(",",":")) for r in value)+"\n]"
    if key=="words":
        return "[\n"+",\n".join(",".join(map(str,value[i:i+8]))
                                  for i in range(0,len(value),8))+"\n]"
    return json.dumps(value,sort_keys=True)


if __name__=="__main__":
    output = Path(sys.argv[1])
    require(not output.exists(),"fresh destination required")
    data = series()
    with output.open("x") as stream:
        stream.write(encode(data)+"\n")
