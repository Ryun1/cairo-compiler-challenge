"""Validate linked division trees against the exact emitted Starknet class."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"division"))
from check_division import SOURCES,term
sys.path.insert(0,str(HERE.parent/"flow"))
from measure import WORK,ENV,digest,revision

PROOFS = [HERE.parent/"division"/p for p in (*SOURCES,"Kernels.lean")]
PROOFS += [HERE.parent/"chains/Backend.lean",HERE/"Forest.lean",HERE/"Encoded.lean"]
CONFIG = '[crate_roots]\ncodec = "."\n[config.global]\nedition = "2024_07"\n'


def build():
    result={}
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        root=Path(folder)
        project=root/"contract"
        project.mkdir()
        (project/"lib.cairo").write_bytes((HERE/"codec.cairo").read_bytes())
        (project/"cairo_project.toml").write_text(CONFIG)
        tools={}
        for tree in ("singlepath","multipath"):
            for tool,source in (("compile","validation/compile.rs"),("extract","division/extract.rs")):
                tools[tree,tool]=root/(tree+"-"+tool)
                subprocess.run([sys.executable,HERE.parent/"flow/link.py",WORK/tree,
                    tools[tree,tool],HERE.parent/source],env=ENV,check=True)
        for tree in ("singlepath","multipath","multipath","singlepath"):
            path=root/(tree+".class")
            with path.open("wb") as out:
                subprocess.run([tools[tree,"compile"],"codec",project],cwd=WORK/tree,env=ENV,
                               check=True,stdout=out)
            report=json.loads(subprocess.check_output([tools[tree,"extract"],path],env=ENV))
            row=dict(revision=revision(WORK/tree),source=digest(HERE/"codec.cairo"),
                     sierra=digest(path),report=report)
            assert result.setdefault(tree,row)==row
    return result


def check(data):
    a,b=data["singlepath"],data["multipath"]
    assert a["source"]==b["source"]==digest(HERE/"codec.cairo")
    assert a["sierra"]==b["sierra"]
    assert a["report"]["hash"]!=b["report"]["hash"]
    text=[p.read_text() for p in PROOFS]+["namespace Checked.DivMod","set_option maxRecDepth 4096"]
    for side,sizes,doc in (("a",[7,8,8],a),("b",[6,8,8],b)):
        rows=doc["report"]["rows"]
        assert [r["straight"] for r in rows]==[False,True,True]
        assert [len(r["words"]) for r in rows]==sizes
        assert [r["i"] for r in rows]==[28,43,52]
        assert [r["cells"][2] for r in rows]==["10000","100","100"]
        for i,row in enumerate(rows):
            text.append(f"def {side}{i} : Site := {term(row)}")
    text.extend(["example : a0.sharedValid true = true := by decide +kernel",
                 "example : a1.valid && a2.valid := by decide +kernel",
                 "example : forkValid b0 b1 b2 = true := by decide +kernel"])
    mutations=0
    for i in range(6):
        for bit in range(1 if i in (1,4) else 64):
            ws=list(map(int,b["report"]["rows"][0]["words"]))
            ws[i]^=1<<bit
            text.append(f"example : ({{ b0 with words := {ws} }} : Site).bothValid = false := by decide +kernel")
            mutations+=1
    for bad in ("{ b1 with x := b0.r }","{ b1 with idx := 42 }","{ b1 with pc := 41 }"):
        text.append(f"example : forkValid b0 {bad} b2 = false := by decide +kernel")
        mutations+=1
    text.append("end Checked.DivMod")
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        path=Path(tmp)/"Check.lean"
        path.write_text("\n".join(text))
        subprocess.run(["lean","-DwarningAsError=true",path],check=True,timeout=240)
    print(mutations,"mutations rejected")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    parser=argparse.ArgumentParser()
    parser.add_argument("--rebuild",action="store_true")
    args=parser.parse_args()
    path=HERE/"encoded.json"
    data=build() if args.rebuild else json.loads(path.read_text())
    check(data)
    if path.exists():
        assert data==json.loads(path.read_text())
    elif args.rebuild:
        with path.open("x") as f:
            json.dump(data,f,sort_keys=True,indent=2)
            f.write("\n")
