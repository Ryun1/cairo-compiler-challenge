"""Extract complete signed instruction words and hint payloads from each release."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from fixtures import HERE, fixture
from measure import ENV, WORK, digest, revision

CASES=("invoice_1","invoice_2","invoice_4","invoice_8","invoice_16","mixed",
       "basket","subtotal","quadratic","cubic","fixed","endpoint","opaque",
       "narrow","over_field")


def sources():
    return {name:digest(HERE/name) for name in ("fixtures.py","capture.py","../u256/words.rs")}


def capture(tree,file,tmp):
    si,ca=tmp/"out.sierra",tmp/"out.casm"
    for cmd in [["cairo-compile","-s",file,si],["sierra-compile",si,ca]]:
        subprocess.run([tree/"target/release"/cmd[0],*cmd[1:]],cwd=tree,env=ENV,
                       check=True,timeout=180)
    raw=json.loads(subprocess.check_output([WORK/(tree.name+"-words"),si],cwd=tree,
                                           env=ENV,text=True,timeout=180))
    if raw["casm"]!=ca.read_text():
        raise ValueError("Standalone compiler and assembler disagree")
    return dict(source=digest(file),sierra=digest(si),casm=digest(ca),
                words=list(map(int,raw["words"])),offsets=raw["hints"],
                hints=[x for x in raw["casm"].splitlines() if x.startswith("%")])


def rebuild():
    trees={"A":WORK/"frontier","B":WORK/"wordprices"}
    def pins():
        return {a:dict(**revision(t),tools={tool:digest(t/"target/release"/tool)
                      for tool in ("cairo-compile","sierra-compile")},
                      driver=digest(WORK/(t.name+"-words"))) for a,t in trees.items()}
    data=dict(compilers=pins(),sources=sources(),programs={})
    with tempfile.TemporaryDirectory(dir=WORK) as directory:
        tmp=Path(directory)
        for key in CASES:
            file=tmp/("invoice_"+key+".cairo")
            file.write_text(fixture(key))
            programs={a:capture(t,file,tmp) for a,t in trees.items()}
            data["programs"][key]=programs
            print(key,*(len(row["words"]) for row in programs.values()),flush=True)
    assert data["compilers"]==pins() and data["sources"]==sources()
    return data


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    p=argparse.ArgumentParser()
    p.add_argument("--run",type=Path)
    args=p.parse_args()
    if args.run and args.run.exists():
        raise ValueError("Use a fresh path")
    data=rebuild()
    if args.run:
        with args.run.open("x") as out:
            json.dump(data,out,sort_keys=True,indent=2)
            out.write("\n")
    else:
        assert data==json.loads((HERE/"assembled.json").read_text())
