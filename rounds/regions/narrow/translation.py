"""Validate the complete assembled words and lifted arithmetic, independently of the compiler."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from fixtures import HERE, CASES as WIDTHS, fixture
from measure import ENV, WORK, digest, revision

FILES=("../Region.lean","../../fusion/Fusion.lean","../../fusion/Emit.lean","../Emit.lean",
       "../wide/Wide.lean","../wide/Guards.lean","../u256/Word.lean","../u256/Encode.lean",
       "../debits/Debit.lean","../debits/EncodeDebit.lean","Narrow.lean","Encode.lean")
CASES=("u64_2","mixed_3","mixed_7","u64_15","half_7","hybrid_9","half_15")


def sources():
    return {name:digest(HERE/name) for name in (*FILES, "../u256/words.rs","translation.py","fixtures.py")}


def decode(word,arity,step,delay):
    flags=word>>48
    if flags not in (0x4828,0x482a,0x4830,0x4832) or word&65535!=32768:
        raise ValueError("Expected [ap]=x+y, ap++")
    pair=[]
    for col,mask in ((1,2),(2,8)):
        offset=((word>>(16*col))&65535)-32768
        if flags&mask:
            i=arity+2+offset
            if not 0<=i<arity:
                raise ValueError("Not a parameter")
        else:
            i=arity+step+delay+offset
            if not arity<=i<arity+step:
                raise ValueError("Not an earlier sum")
        pair.append(i)
    return tuple(pair)


def theorem(name,program):
    widths=WIDTHS[name]
    n=len(widths)
    arity=n+2
    split="true" if 128 in widths else "false"
    words=program["words"]
    code=[decode(w,arity,i,0) for i,w in enumerate(words[:n-1])]
    render=f"bytecode {n} {split} {code}"
    params=[f"x{i}" for i in range(arity)]
    limbs="["+",".join(params)+"]"
    inputs="["+",".join(params[2:])+"]"
    bounds=" ".join(f"(_h{i}:x{i}<2^{w})" for i,w in enumerate([128,128]+widths))
    pcs=list(map(tuple,program["offsets"]))
    proof=f"""
example : defined {arity} {code} := by decide +kernel
example : {render} = {words} := by decide +kernel
example : pcs {n} {split} = {pcs} := by decide +kernel
example : hintText {split} = {json.dumps(program["hints"])} := by decide +kernel
example ({" ".join(params)} : Nat) {bounds} (out : Option Nat) :
    bounded P (Region.run {limbs} {code}) ∧
    (compiled x0 x1 (result (Region.run {limbs} {code})) {split} out ↔
     out = Subtotal.sequential (x0 + R*x1) {inputs}) := by
  have eq : result (Region.run {limbs} {code}) = {inputs}.sum := by
    simp [Region.run, result]{" <;> omega" if n>2 else ""}
  constructor
  · simp [bounded, Region.run, P]
    omega
  rw [eq]
  apply checked _ _ _h0
  · simp [P]
    omega
  · simp [R] <;> omega
"""
    negative=[]
    modified=words.copy()
    # A valid but incorrect frame read in the first low addition.
    modified[0]+=1<<16
    bad=[decode(w,arity,i,0) for i,w in enumerate(modified[:n-1])]
    vector=[int(i==2) for i in range(arity)]
    negative.append(f"""example : result (Region.run {vector} {code}) =
   result (Region.run {vector} {bad}) := by decide +kernel""")
    if name in ("mixed_3","half_7"):
        # Deliberately alter branch offsets, range checks, immediates,
        # aggregate borrow, panic and results, hint text and positions.
        offsets=(0,1,2,4,5,9,15,16,18,19,21,35,37,40,48) if split=="false" else (
            0,1,2,4,8,16,20,26,36,40,42,45,50,55,60,63,67,71,75,79,85,92,99)
        for offset in offsets:
            corrupt=words.copy()
            corrupt[n-1+offset]^=1
            negative.append(f"example : {render} = {corrupt} := by decide +kernel")
        pcs[1]=(pcs[1][0]+1,1)
        negative.append(f"example : pcs {n} {split} = {pcs} := by decide +kernel")
        changed=program["hints"].copy()
        changed[0]=changed[0].replace("<","<=")
        negative.append(f"example : hintText {split} = {json.dumps(changed)} := by decide +kernel")
    return proof,negative


def checks(programs):
    if set(programs)!=set(CASES):
        raise ValueError("Missing program")
    files=[(HERE/name).read_text().removeprefix("import Std\n") for name in FILES]
    start="import Std\n"+"\n".join(files)+"\nnamespace Narrow.Encode\nopen Region Word.Encode\n"
    start+="set_option maxRecDepth 8000\nset_option maxHeartbeats 3000000\n"
    proofs,negative=[],[]
    for name in CASES:
        a,b=programs[name]["A"],programs[name]["B"]
        if len(b["words"])>=len(a["words"]):
            raise ValueError("No size win on "+name)
        proof,bad=theorem(name,b)
        proofs.append(proof)
        negative.extend(bad)
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/"Validate.lean"
        def run(items):
            file.write_text(start+"\n".join(items)+"\nend Narrow.Encode\n")
            return subprocess.run(["lean","-M1600","-DwarningAsError=true",file],text=True,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240)
        ok=run(proofs)
        if ok.returncode or "sorryAx" in ok.stdout or "Narrow.difference_exact" not in ok.stdout or "Narrow.Encode.checked" not in ok.stdout:
            raise ValueError(ok.stdout[-2500:])
        bad=run(negative)
        marker="Tactic `decide` proved that the proposition"
        if bad.returncode==0 or bad.stdout.count(marker)!=len(negative):
            raise ValueError(bad.stdout[:2000])
        return dict(axioms=ok.stdout,programs=len(proofs),rejections=len(negative))


def rebuild():
    trees=dict(A=WORK/"debits",B=WORK/"narrowdebits")
    def pins():
        return {k:dict(**revision(t),tools={tool:digest(t/"target/release"/tool)
                                           for tool in ("cairo-compile","sierra-compile")},
                       driver=digest(WORK/(t.name+"-words"))) for k,t in trees.items()}
    data=dict(compilers=pins(),sources=sources(),programs={})
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        tmp=Path(folder)
        for key in CASES:
            row={}
            file=tmp/("debits_"+key+".cairo")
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
                              hints=[x for x in raw["casm"].splitlines() if x.startswith("%")])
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
