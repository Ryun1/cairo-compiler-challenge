"""Check both available range proof encodings for each live branch."""
import json
from pathlib import Path
import sys
import tempfile
import subprocess

from admission import HERE, WORK, ENV, SPLIT, digest, revision
sys.path.insert(0, str(HERE.parent/"partition"))
import validate
from decode import Decoder

TREE = WORK/"capabilities"
TOOLS = dict(emit=WORK/"be-emit",casm=TREE/"target/release/sierra-compile")
MODES = {"split":"downcast", "cast":SPLIT}
SPECS = {"low":"if x < 100 then x+100 else 42", "high":"if x < 100 then 42 else x-100"}
FILES = [HERE/"Target.lean",HERE/"translation.py",HERE/"emit.rs",validate.HERE/"decode.py",
         validate.HERE/"validate.py",*(validate.HERE/n for n in validate.LEAN),
         *(HERE/(n+".cairo") for n in SPECS)]


def inputs():
    return {str(f.resolve().relative_to(HERE.parent)):digest(f) for f in FILES}


def check(cases):
    assert set(cases)=={name+"_"+mode for name in SPECS for mode in MODES}
    trees = {}
    for key,lines in cases.items():
        name,mode=key.split("_")
        validate.SPECS[key]=(255,SPECS[name])
        tree=Decoder(lines,False).decode()
        assert tree.startswith("(.branch "+str(mode=="split").lower()+" ")
        trees[key]=tree
        bad=lines.copy()
        bad[0]=bad[0].replace("-100","-99")
        try:
            Decoder(bad,False).decode()
        except ValueError:
            continue
        raise ValueError("Accepted wrong decision hint")
    prefix="\n".join((validate.HERE/n).read_text() for n in validate.LEAN)
    prefix+="\n"+(HERE/"Target.lean").read_text()+"\nopen Partition\n"
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/"Validate.lean"
        def run(programs):
            file.write_text(prefix+"".join(validate.theorem(k,v) for k,v in sorted(programs.items())))
            return subprocess.run(["lean","-DwarningAsError=true",file],capture_output=True,
                                  text=True,timeout=90)
        result=run(trees)
        if result.returncode or "sorryAx" in result.stdout or any(
                "'valid_"+k+"'" not in result.stdout for k in trees):
            raise ValueError(result.stderr+result.stdout[-2400:])
        mutants={k:Decoder([s.replace("= 42,","= 41,") for s in lines],False).decode()
                 for k,lines in cases.items()}
        assert all(trees[k]!=v for k,v in mutants.items())
        negative=run(mutants)
        assert negative.returncode!=0 and negative.stdout.count("omega could not prove")>=4,negative.stdout[-900:]
    return dict(trees=trees,axioms=result.stdout)


def main(out):
    def pins():
        return dict(**revision(TREE),inputs=inputs(),tools={k:digest(t) for k,t in TOOLS.items()})
    data=dict(pins=pins(),cases={})
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        si,ca = Path(tmp)/"input.sierra",Path(tmp)/"output.casm"
        for mode,denied in MODES.items():
            for name in SPECS:
                si.write_bytes(subprocess.check_output([TOOLS["emit"],denied,HERE/(name+".cairo")],
                                                       cwd=TREE,env=ENV))
                subprocess.run([TOOLS["casm"],si,ca],cwd=TREE,check=True,
                               env=dict(ENV,PRINT_CASM_BYTECODE_OFFSETS="1"))
                data["cases"][name+"_"+mode]=ca.read_text().splitlines()
    data["proof"]=check(data["cases"])
    assert data["pins"]==pins()
    print(data["proof"]["trees"])
    with out.open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write("\n")


if __name__=="__main__":
    main(Path(sys.argv[1]))
