"""Validate the complete assembled words and lifted arithmetic, independently of the compiler."""
import argparse
import lowering
import re
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from fixtures import HERE, programs as cases
from measure import ENV, WORK, digest, revision

CASES=cases()
FILES=("../../sumproof/Casts.lean","../indexsum/Encode.lean","Tail.lean","Checks.lean","Encode.lean")


def sources():
    return {name:digest(HERE/name) for name in (*FILES, "../u256/words.rs","translation.py","lowering.py",
                                               "fixtures.py","workloads.cairo")}


def theorem(name,program):
    shape=f"Shape.{name}"
    code=f"words {shape}"
    locations=f"locations {shape}"
    hints=f"hintText {shape}"
    words=program["words"]
    pcs=list(map(tuple,program["offsets"]))
    proof=f"""
example : {code} = {words} := by decide +kernel
example : {locations} = {pcs} := by decide +kernel
example : {hints} = {json.dumps(program["hints"])} := by decide +kernel
"""
    bad=[]
    # Mutate reads, both guarded tails, effect operands, range checks,
    # branch targets, gas accounting, return values and failure labels.
    mutations={
        "select_indices": (4,30,35,39,44,45,46,48,50,54,55,58,67,71,76,78,84,87,88,89,92,108,115,117,128,142,147),
        "select_prices": (6,39,44,48,54,80,84,87,88,92,117,130),
        "select_rows": (6,44,45,50,54,55,56,60,78,80,85,88,92,114,116,127,141),
        "match_positions": (9,44,45,46,50,51,54,66,83,84,85,103,110,112,113,124),
        "running_check": (5,24,43,44,45,53,54,57,68,73,79,80,83,84,85,89,103,109,110,132,137),
    }
    for i in mutations[name]:
        corrupt=words.copy()
        corrupt[i]^=1
        bad.append(f"example : {code} = {corrupt} := by decide +kernel")
    pcs[1]=(pcs[1][0]+1,pcs[1][1])
    bad.append(f"example : {locations} = {pcs} := by decide +kernel")
    changed=program["hints"].copy()
    idx=0 if name=="running_check" else 1
    assert " <= " in changed[idx]
    changed[idx]=changed[idx].replace("<=","<")
    bad.append(f"example : {hints} = {json.dumps(changed)} := by decide +kernel")
    return proof,bad


def checks(programs):
    if set(programs)!=set(CASES):
        raise ValueError("Missing program")
    files=[(HERE/name).read_text().removeprefix("import Std\n") for name in FILES]
    start="import Std\n"+"\n".join(files)+"\nnamespace Filter.Encode\n"
    start+="set_option maxRecDepth 8000\nset_option maxHeartbeats 3000000\n"
    proofs,negative,lifts=[],[],[]
    for name in CASES:
        b=programs[name]["B"]
        if programs[name]["A"]["words"]==b["words"]:
            raise ValueError("Expected a different implementation")
        dumps=programs[name]["lowering"]
        lifts.append(lowering.generate(name,dumps))
        proof,bad=theorem(name,b)
        proofs.append(proof)
        negative.extend(bad)
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/"Validate.lean"
        def run(items):
            file.write_text(start+"\n".join(items)+"\nend Filter.Encode\n")
            return subprocess.run(["lean","-M1600","-DwarningAsError=true",file],text=True,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240)
        lifted="end Filter.Encode\nnamespace Tail\n"+"\n".join(lifts)+"\nend Tail\nnamespace Filter.Encode"
        ok=run([*proofs,lifted])
        theorems=("Tail.same","Tail.Checks.compare","Tail.Checks.equality","Tail.Checks.trim")
        count=lifted.count("theorem lifted_")
        if ok.stdout.count("'Tail.lifted_")!=count:
            raise ValueError(ok.stdout[-2200:])
        if ok.returncode or "sorryAx" in ok.stdout or not all(t in ok.stdout for t in theorems):
            raise ValueError(ok.stdout[-2500:])
        marker="Tactic `decide` proved that the proposition"
        # Keep each batch below the Lean diagnostic limit.
        for i in range(0,len(negative),55):
            batch=negative[i:i+55]
            bad=run(batch)
            if bad.returncode==0 or bad.stdout.count(marker)!=len(batch):
                raise ValueError((i,bad.stdout.count(marker),len(batch),bad.stdout[-900:]))
        return dict(axioms=ok.stdout,programs=len(proofs),continuations=count,rejections=len(negative))


def rebuild():
    trees=dict(A=WORK/"filterbase",B=WORK/"guardedtail")
    def pins():
        return {k:dict(**revision(t),tools={tool:digest(t/"target/release"/tool)
                                           for tool in ("cairo-compile","sierra-compile")},
                       driver=digest(WORK/(t.name+"-words"))) for k,t in trees.items()}
    data=dict(compilers=pins(),sources=sources(),programs={})
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        tmp=Path(folder)
        for key in CASES:
            row={}
            file=tmp/("filter_"+key+".cairo")
            file.write_text(CASES[key])
            for arm,tree in trees.items():
                si,ca=tmp/"out.sierra",tmp/"out.casm"
                dump=subprocess.run([tree/"target/release/cairo-compile","-s",file,si],
                                    cwd=tree,env=dict(ENV,RUST_LOG="optimization_dump=trace"),
                                    stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,
                                    check=True,timeout=120)
                phases=lowering.capture(key,dump.stdout)
                if arm=="A":
                    assert all(p["LowerImplicits"]==p["PairLoopIterations"] for p in phases.values())
                    original=phases
                else:
                    assert original.keys()==phases.keys()
                    for function,p in phases.items():
                        assert p["LowerImplicits"]==original[function]["LowerImplicits"]
                    row["lowering"]=phases
                subprocess.run([tree/"target/release/sierra-compile",si,ca],cwd=tree,
                               env=ENV,check=True,timeout=120)
                raw=json.loads(subprocess.check_output([WORK/(tree.name+"-words"),si],
                                                        cwd=tree,env=ENV,text=True,timeout=120))
                if raw["casm"]!=ca.read_text():
                    raise ValueError("Standalone compiler and assembler disagree")
                row[arm]=dict(source=digest(file),sierra=digest(si),casm=digest(ca),
                              words=list(map(int,raw["words"])),offsets=raw["hints"],
                              hints=re.findall(r"%\{.*?%\}",raw["casm"],re.S))
            data["programs"][key]=row
    data["proof"]=checks(data["programs"])
    if pins()!=data["compilers"] or data["sources"]!=sources():
        raise ValueError("Changed source or tools")
    return data


def review(data):
    if data["sources"]!=sources() or data["proof"]!=checks(data["programs"]):
        raise ValueError("Changed proof or translation")
    for key,row in data["programs"].items():
        if row["A"]["source"]!=row["B"]["source"] or row["A"]["source"]!=hashlib.sha256(CASES[key].encode()).hexdigest():
            raise ValueError("Changed input")
        print(key,*(len(row[arm]["words"]) for arm in "AB"))
    print("Validated",data["proof"]["programs"],"assembled programs and rejected",
          data["proof"]["rejections"],"mutations")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path,nargs="?")
    p.add_argument("--rebuild",action="store_true")
    args=p.parse_args()
    if args.output:
        if args.output.exists():
            raise ValueError("Use a new output path")
        result=rebuild()
        with args.output.open("x") as f:
            json.dump(result,f,sort_keys=True,indent=2)
            f.write("\n")
    else:
        data=json.loads((HERE/"translation.json").read_text())
        if args.rebuild:
            if data!=rebuild():
                raise ValueError("Rebuilt words differ")
            print("Rebuilt all bytecode and proofs")
        else:
            review(data)
