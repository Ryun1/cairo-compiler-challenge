"""Extract observations from each program independently, then instantiate Lean."""
import re
from pathlib import Path
import subprocess
import tempfile

from replay import replay, require

HERE=Path(__file__).resolve().parent
SYMBOLS=["#","rc","start","stop","out","end","count","cell0","cell1","cell2",
         "w2","w3","w4","q2","q3","q4"]


def lean_list(xs):
    return "["+",".join(xs)+"]"


def term(t):
    return lean_list(f"({SYMBOLS.index(symbol)}, {coefficient})" for symbol,coefficient in t)


def record(row):
    kind,condition,checks,reads,writes,args=row
    fields=[str(kind=="tail").lower(),
            lean_list(f"({term(x)}, {str(b).lower()})" for x,b in condition),
            lean_list(map(term,checks)),str(list(reads)),
            lean_list(map(term,writes)),lean_list(map(term,args))]
    return "⟨"+", ".join(fields)+"⟩"


def mutations(text,visits,expected):
    # Challenge every active stack operand, keeping offsets in the textual
    # CASM disassembly stable. Surviving aliases are counted, not discarded.
    total=aliases=0
    tested=set()
    for line in text.splitlines():
        m=re.fullmatch(r"(.+); // (\d+)",line)
        if not m or int(m[2]) not in visits:
            continue
        for ref in re.finditer(r"\[(?:fp|ap) \+ (-?\d+)\]",line):
            for delta in (-1,1):
                replacement=line[:ref.start(1)]+str(int(ref[1])+delta)+line[ref.end(1):]
                tested.add(int(m[2]))
                total+=1
                try:
                    result,_=replay(text.replace(line+"\n",replacement+"\n"))
                    aliases+=int(result==expected)
                except (KeyError,ValueError,IndexError):
                    pass
    return total,aliases,len(tested)


def check(folder=HERE):
    code=(HERE/"Forward.lean").read_text()+"\nnamespace Record\nset_option maxHeartbeats 4000000\n"
    for name,count in (("invoices",8),("actions",15)):
        for side in ("before","after"):
            text=(folder/f"{name}_{side}.casm").read_text()
            outcomes,visits=replay(text)
            require(len(outcomes)==sum(outcomes.values())==count)
            if side=="before":
                old=outcomes
            else:
                require(old==outcomes)
                results=mutations(text,visits,old)
                require(results==((374,0,100) if name=="invoices" else (688,0,184)))
                print(name,"operand mutations, unchanged, instructions",results,flush=True)
            print(name,side,"paths",len(outcomes),"visited",len(visits),flush=True)
            data=",\n  ".join(map(record,sorted(outcomes)))
            code+=f"def {name}_{side} : List Exit := [\n  {data}]\n"
        code+=f"""
theorem {name} (eval : Term → Nat) (e : Exit) :
    (e ∈ {name}_before ∧ admits eval e) ↔
    (e ∈ {name}_after ∧ admits eval e ∧ aligned e = true) :=
  equivalent {name}_before {name}_after rfl (by decide) eval e
#print axioms {name}
"""
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/"Proof.lean"
        file.write_text(code+"end Record\n")
        run=subprocess.run(["lean","-DwarningAsError=true",file],text=True,
                           capture_output=True,timeout=120)
        print(run.stdout[-1024:],run.stderr)
        run.check_returncode()
        require(run.stdout.count("depends on axioms")==4 and
                "sorryAx" not in run.stdout and "native" not in run.stdout)


if __name__=="__main__":
    check()
