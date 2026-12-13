"""Check that the lifted SSA proof fails on changed effects and operands."""
import json
from pathlib import Path
import re
import subprocess
import tempfile

import lowering

HERE=Path(__file__).resolve().parent


def corruptions(phases):
    n=max(lowering.ids(phases["LowerImplicits"]))+1
    code=phases["PairLoopIterations"]
    lines=code.splitlines()
    for i,line in enumerate(lines):
        ids=lowering.ids(line)
        if not ids or ids[0]<n:
            continue
        if line.endswith(" <- 1"):
            yield i,line[:-1]+"2"
        elif "::{loop#0}(" in line:
            # Substitute the existing range-check operand for the
            # carried state operand in the copied direct transfer.
            transfer,args=line.rsplit("(",1)
            operands=args[:-1].split(", ")
            assert operands[0]!=operands[-1]
            operands[-1]=operands[0]
            yield i,transfer+"("+", ".join(operands)+")"
        elif " <- core::panic_with_const_felt252" in line:
            yield i,re.sub(r"<[0-9]+>","<3>",line)


def review(programs):
    examples=[]
    for name,program in programs.items():
        for i,phases in enumerate(program["lowering"].values()):
            for line,changed in corruptions(phases):
                data=phases.copy()
                new=data["PairLoopIterations"].splitlines()
                new[line]=changed
                data["PairLoopIterations"]="\n".join(new)
                examples.append(lowering.certificate(f"{name}_{i}_{line}",data))
    assert len(examples)==33 and all(examples)
    start=(HERE/"Tail.lean").read_text()+"\nnamespace Tail\n"
    start+="set_option maxRecDepth 8000\nset_option maxHeartbeats 3000000\n"
    with tempfile.TemporaryDirectory() as folder:
        file=Path(folder)/"Reject.lean"
        file.write_text(start+"\n".join(examples)+"\nend Tail\n")
        run=subprocess.run(["lean","-M1600",file],text=True,stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT,timeout=240)
        if run.returncode==0 or run.stdout.count("error: Type mismatch")!=len(examples):
            raise ValueError((len(examples),run.stdout[:650]))
    print("Rejected",len(examples),"changes to return operands, steps and failures in the SSA")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    review(json.loads((HERE/"translation.json").read_text())["programs"])
