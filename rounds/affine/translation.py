"""Check emitted straight-line code, decision trees and a guarded subtraction."""
import json
import re
from pathlib import Path
import subprocess
import sys
import tempfile

from bench_affine import HERE, PROGRAMS, fixture
from measure import WORK, ENV, digest, revision
sys.path.insert(0,str(HERE.parent/"partition"))
import validate
from decode import Decoder

SOURCE = {
    "translate":[("add",91),("sub",17),("add",2048),("sub",32)],
    "scale":[("mul",3),("mul",11),("mul",5)],
    "index":[("mul",4),("add",32),("mul",8),("sub",256)],
    "cancel":[("add",70000),("sub",70000)],
    "stride":[("add",7),("mul",5),("add",3),("mul",11),("add",6)],
}
validate.SPECS["clip"]=(255,"if x < 100 then 0 else x-100+40")
V = validate.HERE
FILES = [HERE/n for n in ("Affine.lean","Emit.lean","translation.py","reverse.casm","bench_affine.py")]
FILES += [V/n for n in ("../induction/Guard.lean","Partition.lean","validate.py","decode.py")]
FILES += [fixture(n) for n in PROGRAMS]


def inputs():
    return {str(f.resolve().relative_to(HERE.parent)):digest(f) for f in FILES}


def straight(name, lines):
    # All registers, offsets, zero cells, opcodes and the final return
    # must match Lean's canonical rendering of the extracted coefficients.
    code = [s.split(" // ")[0] for s in lines]
    m,k=1,0
    for op,v in re.findall(r" ([*+]) ([0-9]+), ap\+\+;", "\n".join(code)):
        if op=="*":
            m=int(v)
        else:
            k=int(v)
    source="["+",".join(f"(.{op} {n},4294967295)" for op,n in SOURCE[name])+"]"
    return f"""
example : Affine.render {m} {k} = {json.dumps(code)} := by decide
theorem correct_{name} (x : Nat) (hx : x < 256) :
    Affine.run x {source} = some (Affine.word {m} {k} x) := by
  have hp : 2^129 < Guard.P := by decide
  unfold Affine.word
  rw [Nat.mod_eq_of_lt (show x*{m} < Guard.P by omega)]
  rw [Nat.mod_eq_of_lt (show x*{m}+{k} < Guard.P by omega)]
  simp only [Affine.run,Affine.eval]
  repeat' first | rw [ite_eq_left (by omega)] | rw [Option.bind_some]
  simp <;> omega
#print axioms correct_{name}
"""


def check(programs):
    assert set(programs)==set(PROGRAMS)
    assert programs["reverse"]==(HERE/"reverse.casm").read_text().splitlines()
    prefix="\n".join((V/n).read_text() for n in ("../induction/Guard.lean","Partition.lean"))
    prefix+="\n"+(HERE/"Affine.lean").read_text().removeprefix("import Std")
    prefix+="\n"+(HERE/"Emit.lean").read_text()+"\nopen Partition\n"
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/"Check.lean"
        def run(codes):
            body="".join(straight(n,codes[n]) for n in SOURCE)
            for name in ("clip","guarded"):
                tree=Decoder(codes[name],False).decode()
                body+=validate.theorem(name,tree)
            file.write_text(prefix+body)
            return subprocess.run(["lean","-DwarningAsError=true",file],text=True,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90)
        ok=run(programs)
        if ok.returncode or "sorryAx" in ok.stdout or ok.stdout.count("'correct_")!=len(SOURCE):
            raise ValueError(ok.stdout[:2600])
        bad={n:rows.copy() for n,rows in programs.items()}
        for name,old,new in [("translate","+ 2090","+ 2091"),("index","* 32","* 33"),
                             ("stride","+ 424","+ 425"),("scale","* 165","* 166"),
                             ("clip","+ 60","+ 59"),("guarded","+ 87","+ 86")]:
            bad[name]=[s.replace(old,new) for s in bad[name]]
            assert bad[name]!=programs[name]
        fail=run(bad)
        assert fail.returncode and fail.stdout.count("omega could not prove")>=6,fail.stdout[-700:]
        bad={n:rows.copy() for n,rows in programs.items()}
        bad["cancel"]=[s.replace("fp + -3","fp + -4") for s in bad["cancel"]]
        fail=run(bad)
        assert fail.returncode and "decide" in fail.stdout
    return ok.stdout


def main(out):
    trees=dict(A=WORK/"capabilities",B=WORK/"affine")
    def pins():
        return {a:dict(**revision(t),tools={n:digest(t/"target/release"/n)
                       for n in ("cairo-compile","sierra-compile")}) for a,t in trees.items()}
    data=dict(revisions=pins(),inputs=inputs(),A={},B={})
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        si,ca=Path(tmp)/"in.sierra",Path(tmp)/"out.casm"
        for arm,t in trees.items():
            for name in PROGRAMS:
                subprocess.run([t/"target/release/cairo-compile","-s",fixture(name),si],
                               check=True,cwd=t,env=ENV)
                subprocess.run([t/"target/release/sierra-compile",si,ca],check=True,cwd=t,
                               env=dict(ENV,PRINT_CASM_BYTECODE_OFFSETS="1"))
                data[arm][name]=ca.read_text().splitlines()
    data["proof"]=check(data["B"])
    assert data["revisions"]==pins()
    with out.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    main(Path(sys.argv[1]))
