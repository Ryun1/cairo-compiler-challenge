"""Validate the complete assembled words and lifted arithmetic, independently of the compiler."""
import argparse
import re
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from fixtures import HERE, CASES, fixture
from measure import ENV, WORK, digest, revision

FILES=("../../sumproof/Casts.lean","../indexsum/Index.lean","../indexsum/Encode.lean",
       "../advance/Encode.lean","../../signed/Signed.lean","../../signedmul/Product.lean",
       "Totals.lean","Projection.lean","Encode.lean")
RETAIN={"past_max","large_product","large_debit"}


def sources():
    return {name:digest(HERE/name) for name in (*FILES, "../u256/words.rs","translation.py","fixtures.py")}


def theorem(name,program):
    x,y,w,op=CASES[name]
    shape=f"⟨{w==64},{bool(y)},{op=='sub'}⟩".lower()
    operation="sub" if op=="sub" else "add"
    lo,hi=-(1<<(x-1)),(1<<(x-1))-1
    if y:
        corners=[a*b for a in (lo,hi) for b in (-(1<<(y-1)),(1<<(y-1))-1)]
        lo,hi=min(corners),max(corners)
    term=f"(⟨{lo},{hi}⟩ : Range)"
    radius=1<<(w-1)
    code=f"words {shape}"
    locations=f"positions {shape}"
    hints=f"hintText {shape}"
    bound=f"safe .{operation} {term} (width {radius}) (2^32-1)"
    if name in RETAIN:
        return f"""
example : ¬ {bound} := by
  simp only [safe,subset,prefixRange,band,width]
  decide +kernel
""",[]
    words=program["words"]
    pcs=list(map(tuple,program["offsets"]))
    proof=f"""
example : {code} = {words} := by decide +kernel
example : {locations} = {pcs} := by decide +kernel
example : {hints} = {json.dumps(program["hints"])} := by decide +kernel
"""
    proof+=f"""
example (events : List Event) (valid : ∀ e ∈ events, allowed {term} e) (i : Nat)
    (hi : i ≤ 2^32-1) :
    original .{operation} {radius} (2^32-1) events i 0 =
    promoted .{operation} {radius} (2^32-1) events i 0 := by
  have guard : {bound} := by
    simp only [safe,subset,prefixRange,band,width]
    decide +kernel
  exact initial _ _ _ (by decide) _ guard events valid i hi
example (v : Int) (flag : Nat) (ok : inside (width {radius}) v) :
    (Projection.admits {radius} (scalar {shape}).toNat (remainder {shape}).toNat
        (v%P).toNat flag ↔ flag ≠ 0) ∧ project {radius} (v%P) = v :=
  Projection.projection _ _ _ _ _ (by decide) (by decide +kernel) (by decide +kernel) ok
"""
    if y:
        proof+=f"""
example (l r : Int) (hl : inside (width (2^{x-1})) l) (hr : inside (width (2^{y-1})) r) :
    inside {term} (l*r) := by
  apply corners _ _ _ _ _ hl hr
  simp only [rectangle,inside,width]
  decide +kernel
"""
    else:
        proof+=f"""
example (l : Int) (h : inside (width (2^{x-1})) l) : inside {term} l := h
"""
    bad=[]
    # Alter counter, projection, argument order, charge expression,
    # memory references, failure messages, tail targets and gas checks.
    mutations={
        "change":(5,33,36,43,44,46,47,77,85,86,90,99,106,109,110,116,118,122,125,127,132,135,139,177),
        "delta":(115,116,118,119,122,124,125,128,132,134,139,174),
        "restock":(38,39,49,112,113,180),
        "discount":(49,112,177),
        "adjustment":(40,46,47,59,116,121,125,142,143,159,161,165),
        "balance":(46,52,55,58,59,103,106,108,109,112,114,119,125,129,135,138,141,142,145,158,160,164,221),
        "deduct":(2,8,10,44,50,51,53,55,65,71,74,77,78,81,94,96,100,152),
    }
    for i in mutations.get(name,()):
        corrupt=words.copy()
        corrupt[i]^=1
        bad.append(f"example : {code} = {corrupt} := by decide +kernel")
    if name in ("change","delta","balance","deduct"):
        pcs[1]=(pcs[1][0]+1,1)
        bad.append(f"example : {locations} = {pcs} := by decide +kernel")
        changed=program["hints"].copy()
        idx=1 if name=="deduct" else 2
        changed[idx]=changed[idx].replace("<","<=")
        bad.append(f"example : {hints} = {json.dumps(changed)} := by decide +kernel")
    return proof,bad


def checks(programs):
    if set(programs)!=set(CASES):
        raise ValueError("Missing program")
    files=[(HERE/name).read_text().removeprefix("import Std\n") for name in FILES]
    start="import Std\n"+"\n".join(files)+"\nnamespace Signed.Totals.Encode\nopen Signed Signed.Totals\n"
    start+="set_option maxRecDepth 8000\nset_option maxHeartbeats 3000000\n"
    proofs,negative=[],[]
    for name in CASES:
        b=programs[name]["B"]
        if (name in RETAIN)!=(programs[name]["A"]==b):
            raise ValueError("Expected exactly the out-of-range shapes unchanged")
        proof,bad=theorem(name,b)
        proofs.append(proof)
        negative.extend(bad)
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/"Validate.lean"
        def run(items):
            file.write_text(start+"\n".join(items)+"\nend Signed.Totals.Encode\n")
            return subprocess.run(["lean","-M1600","-DwarningAsError=true",file],text=True,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240)
        ok=run(proofs)
        theorems=("Signed.Totals.initial","Signed.Totals.Projection.projection",
                  "Signed.multiply","Signed.unique")
        if ok.returncode or "sorryAx" in ok.stdout or not all(t in ok.stdout for t in theorems):
            raise ValueError(ok.stdout[-2500:])
        marker="Tactic `decide` proved that the proposition"
        # Keep each batch below the Lean diagnostic limit.
        for i in range(0,len(negative),55):
            batch=negative[i:i+55]
            bad=run(batch)
            if bad.returncode==0 or bad.stdout.count(marker)!=len(batch):
                raise ValueError((i,bad.stdout.count(marker),len(batch),bad.stdout[-900:]))
        return dict(axioms=ok.stdout,programs=len(proofs)-len(RETAIN),preserved=len(RETAIN),rejections=len(negative))


def rebuild():
    trees=dict(A=WORK/"signedbase",B=WORK/"signedtotals")
    def pins():
        return {k:dict(**revision(t),tools={tool:digest(t/"target/release"/tool)
                                           for tool in ("cairo-compile","sierra-compile")},
                       driver=digest(WORK/(t.name+"-words"))) for k,t in trees.items()}
    data=dict(compilers=pins(),sources=sources(),programs={})
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        tmp=Path(folder)
        for key in CASES:
            row={}
            file=tmp/("signedtotals_"+key+".cairo")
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
