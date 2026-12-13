"""A B B A capture of a single compiler with budget 0 and 256."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from unittest.mock import patch

from program import require

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"translation"))
import capture
from capture import WORK, ENV, host, revision, digest

TREE = WORK/"tail"
RELEASE = TREE/"target/release"
TEMP = WORK/"tailproofrun"
COMMIT = "cf0b47df83f8ba246eb7a599fabd26fdb3973bf5"
BUDGETS = {"A":0, "B":256}
SOURCES = ("collect.py","frontend.rs","assemble.rs","../translation/capture.py",
           "../language/workloads.cairo")
TESTS = ("iterated","streaming","prefix","prices","last")
CONTROLS = ("checksum","polynomial","indexed")


def sources():
    language = (HERE/"../language/workloads.cairo").read_text()
    result = {}
    for name in TESTS+CONTROLS:
        if name in ("last","prices"):
            continue
        body = re.search(r"fn "+name+r"\(.*?\n}\n",language,re.S)
        result[name] = "pub "+body[0]
    result["checksum"] = ('#[feature("byte-span")]\nuse core::byte_array::ToByteSpanTrait;\n'
                          +result["checksum"])
    result["prices"] = """pub fn prices(input: Span<u128>) -> u128 {
    let mut sum = 0_u128;
    for value in input {
        sum += *value;
    };
    sum
}
"""
    result["last"] = """pub fn last(input: Span<u32>) -> (u64, u64) {
    let mut total = 0_u64;
    let mut last = 0_u64;
    for value in input {
        last = (*value).into();
        total += last;
    };
    (total, last)
}
"""
    return result


def frontend(binary):
    deps = RELEASE/"deps"
    meta = RELEASE/".fingerprint"
    checksum = digest(RELEASE/"cairo-compile")
    [cli] = [p for p in deps.glob("cairo_compile-*") if not p.suffix and digest(p)==checksum]
    parent = meta/cli.name.replace("_","-")/"bin-cairo-compile.json"
    command = ["rustc","--edition=2024","-O","-C","overflow-checks=yes","-L","dependency="+str(deps)]
    pins = {}
    for lib in ("cairo_lang_compiler","cairo_lang_filesystem"):
        [value] = [v for _,name,_,v in json.loads(parent.read_text())["deps"] if name==lib]
        key = value.to_bytes(8,"little").hex()
        [matched] = [p for p in meta.glob(lib.replace("_","-")+"-*/lib-"+lib)
                     if p.read_text()==key]
        parent = matched.with_suffix(".json")
        artifact = deps/("lib"+lib+"-"+matched.parent.name.split("-")[-1]+".rlib")
        command.extend(["--extern",lib+"="+str(artifact)])
        pins[lib] = digest(artifact)
    subprocess.run([*command,HERE/"frontend.rs","-o",binary],cwd=TREE,env=ENV,check=True)
    return pins


def parse(sierra, output, tr):
    words,hints,casm = output.split("\n",2)
    sizes,trace = {},[]
    for line in tr.splitlines():
        if line.startswith("type "):
            _,key,n = line.split()
            sizes[key] = int(n)
        else:
            trace.append(json.loads(line))
    return dict(sierra=sierra,trace=trace,sizes=sizes,words=json.loads(words),hints=hints,casm=casm)


def alpha(source):
    # Registering a budget, including explicit zero, can shift interned IDs.
    names = {}
    def number(m):
        return "["+str(names.setdefault(m[1],len(names)))+"]"
    return re.sub(r"\[(\d+)\]",number,source.rstrip())


def one(root,arm,name,body):
    src = root/(name+".cairo")
    src.write_text(body)
    def run(*command):
        return subprocess.run(command,cwd=TREE,env=ENV,check=True,text=True,
                              capture_output=True,timeout=90)
    sierra = run(root/"frontend",str(BUDGETS[arm]),src).stdout
    if arm == "A":
        expected = run(RELEASE/"cairo-compile","-s",src).stdout
        require(alpha(sierra)==alpha(expected),"default CLI mismatch")
        default = src.with_suffix(".default.sierra")
        default.write_text(expected)
        default_asm = src.with_suffix(".default.casm")
        run(RELEASE/"sierra-compile",default,default_asm)
    artifact = src.with_suffix(".sierra")
    artifact.write_text(sierra)
    out = run(root/"extract",artifact)
    program = parse(sierra,out.stdout,out.stderr)
    asm = src.with_suffix(".casm")
    run(RELEASE/"sierra-compile",artifact,asm)
    require(program["casm"]==asm.read_text(),"backend CLI mismatch")
    if arm=="A":
        require(program["casm"]==default_asm.read_text(),"default CASM mismatch")
        program["default_sha256"] = digest(default)
    return program


def sample(arm,group):
    raw = json.dumps(group,sort_keys=True).encode()
    return dict(arm=arm,budget=BUDGETS[arm],sha256=hashlib.sha256(raw).hexdigest())


def pins():
    rev = revision(TREE)
    require(rev["commit"]==COMMIT,"compiler drift")
    return dict(**rev,frontend=digest(RELEASE/"cairo-compile"),backend=digest(RELEASE/"sierra-compile"))


def collect():
    TEMP.mkdir(parents=True,exist_ok=True)
    data = dict(revision=pins(),machine=host(),sources={p:digest(HERE/p) for p in SOURCES},
                cases=sources(),samples=[],programs={})
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        root = Path(tmp)
        data["libraries"] = frontend(root/"frontend")
        with patch.object(capture,"HERE",HERE):
            data["libraries"].update(capture.link(TREE,root/"extract"))
        for arm in "ABBA":
            group = {k:one(root,arm,k,v) for k,v in data["cases"].items()}
            require(group == data["programs"].setdefault(arm,group),"unstable sample")
            report = sample(arm,group)
            data["samples"].append(report)
            print(report,flush=True)
    require(data["revision"]==pins(),"compiler changed")
    return data


if __name__ == "__main__":
    path = Path(sys.argv[1])
    require(not path.exists(),"fresh output path required")
    receipt = collect()
    with path.open("x") as stream:
        json.dump(receipt,stream,sort_keys=True,indent=0,separators=(",",":"))
        stream.write("\n")
