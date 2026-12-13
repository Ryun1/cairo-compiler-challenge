"""Validate the complete assembled words and lifted arithmetic, independently of the compiler."""
import argparse
import re
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from applications import HERE
from fixtures import CASES,fixture
from measure import ENV, WORK, digest, revision

FILES=("../../sumproof/Casts.lean","../indexsum/Index.lean","../indexsum/Encode.lean",
       "Advance.lean","Encode.lean")
SHAPES={"tiny":"short","small":"short","basic":"short","big":"long","wide":"long",
        "weighted":"weighted","invoice":"invoice","dot":"dot","receipt":"dot","past_bound":"dot"}


def sources():
    return {name:digest(HERE/name) for name in (*FILES, "../u256/words.rs","translation.py","../indexsum/fixtures.py","applications.py")}


def theorem(name,program):
    shape=SHAPES[name]
    item,width=CASES[name]
    base=2**item-1
    factor={"weighted":2**16-1,"invoice":2**16,"dot":2**32-1,"receipt":2**32-1}.get(name,1)
    cap=base*factor
    code=f"words {shape}"
    locations=f"positions {shape}"
    hints=f"hintText {shape}"
    if name=="past_bound":
        code,locations,hints="fullProduct","fullPositions","fullHints"
    words=program["words"]
    pcs=list(map(tuple,program["offsets"]))
    proof=f"""
example : {code} = {words} := by decide +kernel
example : {locations} = {pcs} := by decide +kernel
example : {hints} = {json.dumps(program["hints"])} := by decide +kernel
"""
    if name!="past_bound":
        proof+=f"""
example (x y : Nat) (hx : x < 2^{item}) (hy : y ≤ {factor}) : x*y ≤ {cap} := by
  exact Nat.mul_le_mul (show x ≤ {base} by omega) hy
example (events : List Event) (ok : ∀ e ∈ events, valid {cap} e) :
    source (2^{width}-1) (2^32-1) events 0 0 =
      promoted (2^{width}-1) (2^32-1) events 0 0 :=
  initial _ _ {cap} (by decide) (by decide) events ok 0 (by decide)
"""
    bad=[]
    # Alter counter, projection, argument order, charge expression,
    # memory references, failure messages, tail targets and gas checks.
    mutations={
        "basic":(5,33,36,41,43,44,45,46,47,77,84,85,86,90,99,106,109,110,116,120,124,127,136,147,174),
        "wide":(115,116,118,119,122,124,125,128,135,140,149,181),
        "invoice":(39,40,49,97,103,110,112,121,123),
        "weighted":(48,104,110,119),
        "receipt":(46,52,53,55,56,57,58,59,103,106,108,109,112,114,119,125,129,135,138,141,142,145,208),
        "past_bound":(46,52,55,58,106,109,112,114,115,116,117,119,120,121,125,129,144,147,150,151,154,209),
    }
    for i in mutations.get(name,()):
        corrupt=words.copy()
        corrupt[i]^=1
        bad.append(f"example : {code} = {corrupt} := by decide +kernel")
    if name in ("basic","wide","receipt","past_bound"):
        pcs[1]=(pcs[1][0]+1,1)
        bad.append(f"example : {locations} = {pcs} := by decide +kernel")
        changed=program["hints"].copy()
        changed[2]=changed[2].replace("<","<=")
        bad.append(f"example : {hints} = {json.dumps(changed)} := by decide +kernel")
    return proof,bad


def checks(programs):
    if set(programs)!=set(CASES):
        raise ValueError("Missing program")
    files=[(HERE/name).read_text().removeprefix("import Std\n") for name in FILES]
    start="import Std\n"+"\n".join(files)+"\nnamespace Advance.Encode\nopen Index Index.Encode Index.Encode.Shape\n"
    start+="set_option maxRecDepth 8000\nset_option maxHeartbeats 3000000\n"
    proofs,negative=[],[]
    for name in CASES:
        b=programs[name]["B"]
        proof,bad=theorem(name,b)
        proofs.append(proof)
        negative.extend(bad)
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/"Validate.lean"
        def run(items):
            file.write_text(start+"\n".join(items)+"\nend Advance.Encode\n")
            return subprocess.run(["lean","-M1600","-DwarningAsError=true",file],text=True,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240)
        ok=run(proofs)
        theorems=("Index.simulate","Index.Encode.projection","Advance.closed","Advance.address",
                  "Advance.first","Advance.Encode.full_check")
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
    trees=dict(A=WORK/"indexsum",B=WORK/"advance")
    def pins():
        return {k:dict(**revision(t),tools={tool:digest(t/"target/release"/tool)
                                           for tool in ("cairo-compile","sierra-compile")},
                       driver=digest(WORK/(t.name+"-words"))) for k,t in trees.items()}
    data=dict(compilers=pins(),sources=sources(),programs={})
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        tmp=Path(folder)
        for key in CASES:
            row={}
            file=tmp/("indexsum_"+key+".cairo")
            file.write_text(fixture(key))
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
        if row["A"]["source"]!=row["B"]["source"] or row["A"]["source"]!=hashlib.sha256(fixture(key).encode()).hexdigest():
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
