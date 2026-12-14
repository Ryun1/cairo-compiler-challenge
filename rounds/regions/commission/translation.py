"""Validate the two commission wrappers from assembled staking project bodies."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from stake import HERE, DOWN, UP, cycle

FILES = ("Ratio.lean","Encode.lean","translation.py","stake.json")


def claim(export,up,packets):
    kind="true" if up else "false"
    label=f"words {kind}"
    words=list(map(int,export["words"]))
    hints=[line for i in export["casm"] for line in i.splitlines() if line.startswith("%")]
    locations=list(map(tuple,export["hints"]))
    assert len(hints)==4
    proof=f"""
example : {label} = {words} := by decide +kernel
example : pcs {kind} = {locations} := by decide +kernel
example : hints = {json.dumps(hints)} := by decide +kernel
example : packet = {packets} := by decide +kernel
"""
    # Every word must be bound, including replay of both jump targets,
    # both success limbs and the complete panic code. Mutate every word.
    reject=[]
    for pc in range(len(words)):
        changed=words.copy()
        changed[pc]^=1
        reject.append(f"example : {label} = {changed} := by decide +kernel")
    for i in range(4):
        altered=locations.copy()
        altered[i]=(altered[i][0]+1,1)
        reject.append(f"example : pcs {kind} = {altered} := by decide +kernel")
        text=hints.copy()
        text[i]=text[i].replace("ap + 0","ap + 1",1)
        assert text[i]!=hints[i]
        reject.append(f"example : hints = {json.dumps(text)} := by decide +kernel")
    return proof,reject


def checks(data):
    head=(HERE/"Ratio.lean").read_text()+"\n"+(HERE/"Encode.lean").read_text()
    head+="\nopen Ratio.Encode\nset_option maxRecDepth 4096\n"
    proofs=[]
    negatives=[]
    for name in (DOWN,UP):
        key="staking::utils::"+name
        packets={tuple(int(x) for x in s["result"]) for run in data["runs"].values()
                 for s in run["samples"] if s["function"]==key and s["status"]=="panic"}
        [packet]=packets
        export=data["runs"]["B"]["exports"][key]
        proof,reject=claim(export,name==UP,list(packet))
        proofs.append(proof)
        negatives.extend(reject)
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"Translation.lean"
        def run(code):
            path.write_text(head+"\n".join(code))
            return subprocess.run(["lean","-j1","-M1800","-DmaxErrors=256","-DwarningAsError=true",path],
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=240)
        ok=run(proofs)
        if ok.returncode or "sorryAx" in ok.stdout or "Ratio.Encode.verified" not in ok.stdout:
            raise ValueError(ok.stdout[:3000])
        bad=run(negatives)
        if bad.returncode==0 or bad.stdout.count("Tactic `decide` proved that the proposition")!=len(negatives):
            raise ValueError(bad.stdout[:1800]+bad.stdout[-1200:])
        print("Certified",len(proofs),"programs and rejected",len(negatives),"mutations")
        return dict(axioms=ok.stdout,programs=len(proofs),rejections=len(negatives),
                    lean=subprocess.check_output(["lean","--version"],text=True).strip())


def receipt():
    data=json.loads((HERE/"stake.json").read_text())
    return dict(sources={f:cycle.digest(HERE/f) for f in FILES},result=checks(data))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    if sys.argv[1:]:
        [out]=sys.argv[1:]
        proof=receipt()
        with Path(out).open("x") as fp:
            json.dump(proof,fp,indent=2,sort_keys=True)
            fp.write("\n")
    else:
        assert receipt()==json.loads((HERE/"proof.json").read_text())
