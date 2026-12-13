"""Validate the complete assembled words and lifted arithmetic, independently of the compiler."""
import argparse
import re
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from fixtures import HERE, programs as cases
from measure import ENV, WORK, digest, revision

CASES=cases()
FILES=("../../sumproof/Casts.lean","../indexsum/Encode.lean","../../signed/Signed.lean",
       "../../signedmul/Product.lean","../signedtotals/Totals.lean","../signedtotals/Projection.lean",
       "Collective.lean","Encode.lean","Programs.lean")


def sources():
    return {name:digest(HERE/name) for name in (*FILES, "../u256/words.rs","translation.py",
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
    # Alter counter, projection, argument order, charge expression,
    # memory references, failure messages, tail targets and gas checks.
    mutations={
        "movements":(4,32,42,45,46,47,90,94,106,107,112,117,118,119,124,148,181,227),
        "positions":(44,117,118,124,146,176,181,184,219),
        "moments":(46,108,118,119,125,149),
        "covariance":(44,58,60,61,62,140,141,142,152,153,154,155,156,157,162,186,210,231,252,396,408),
        "revenue":(46,110,120,121,127,149,151,159),
        "inventory":(40,41,44,45,46,48,50,52,55,60,69,77,91,169,179,180,181,187,209,233,320,325),
        "risk":(46,66,149,159,161,163,165,168,184,208,232,319),
    }
    for i in mutations[name]:
        corrupt=words.copy()
        corrupt[i]^=1
        bad.append(f"example : {code} = {corrupt} := by decide +kernel")
    pcs[1]=(pcs[1][0]+1,pcs[1][1])
    bad.append(f"example : {locations} = {pcs} := by decide +kernel")
    changed=program["hints"].copy()
    idx=4 if name=="inventory" else 2
    assert " % PRIME < " in changed[idx]
    changed[idx]=changed[idx].replace("<","<=")
    bad.append(f"example : {hints} = {json.dumps(changed)} := by decide +kernel")
    return proof,bad


def checks(programs):
    if set(programs)!=set(CASES):
        raise ValueError("Missing program")
    files=[(HERE/name).read_text().removeprefix("import Std\n") for name in FILES]
    start="import Std\n"+"\n".join(files)+"\nnamespace Collective.Encode\n"
    start+="set_option maxRecDepth 8000\nset_option maxHeartbeats 3000000\n"
    proofs,negative=[],[]
    for name in CASES:
        b=programs[name]["B"]
        if programs[name]["A"]["words"]==b["words"]:
            raise ValueError("Expected a different implementation")
        proof,bad=theorem(name,b)
        proofs.append(proof)
        negative.extend(bad)
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/"Validate.lean"
        def run(items):
            file.write_text(start+"\n".join(items)+"\nend Collective.Encode\n")
            return subprocess.run(["lean","-M1600","-DwarningAsError=true",file],text=True,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240)
        ok=run(proofs)
        theorems=("Collective.initial","Collective.projects","Collective.Programs.certified",
                  "Collective.Programs.amount","Collective.Programs.equivalent",
                  "Collective.Projection.signed64","Collective.Projection.signed128",
                  "Collective.Projection.unsigned","Signed.multiply","Signed.unique")
        if ok.returncode or "sorryAx" in ok.stdout or not all(t in ok.stdout for t in theorems):
            raise ValueError(ok.stdout[-2500:])
        marker="Tactic `decide` proved that the proposition"
        # Keep each batch below the Lean diagnostic limit.
        for i in range(0,len(negative),55):
            batch=negative[i:i+55]
            bad=run(batch)
            if bad.returncode==0 or bad.stdout.count(marker)!=len(batch):
                raise ValueError((i,bad.stdout.count(marker),len(batch),bad.stdout[-900:]))
        return dict(axioms=ok.stdout,programs=len(proofs),rejections=len(negative))


def rebuild():
    trees=dict(A=WORK/"signedtotals",B=WORK/"multitotal")
    def pins():
        return {k:dict(**revision(t),tools={tool:digest(t/"target/release"/tool)
                                           for tool in ("cairo-compile","sierra-compile")},
                       driver=digest(WORK/(t.name+"-words"))) for k,t in trees.items()}
    data=dict(compilers=pins(),sources=sources(),programs={})
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        tmp=Path(folder)
        for key in CASES:
            row={}
            file=tmp/("multi_"+key+".cairo")
            file.write_text(CASES[key])
            for arm,tree in trees.items():
                si,ca=tmp/"out.sierra",tmp/"out.casm"
                for args in [["cairo-compile","-s",file,si],["sierra-compile",si,ca]]:
                    subprocess.run([tree/"target/release"/args[0],*args[1:]],
                                   cwd=tree,env=ENV,check=True,timeout=120)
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
