"""Check two SHRiNCS residue kernels against exactly matched CASM."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from measure import ENV, HERE, WORK, digest, revision

DIVISORS = (135,143)


def source(d):
    return f"""use core::num::traits::DivRem;
pub fn recover(x: u64) -> (u8,u8) {{
    let residue = x % {d};
    let (hi,lo) = DivRem::div_rem(residue, 128);
    (hi.try_into().unwrap(),lo.try_into().unwrap())
}}
"""


def inputs():
    return {k:digest(HERE/k) for k in ("residue.py","Residue.lean","Split.lean")}


def proof(programs, tmp):
    def lean(code):
        path = tmp/"Check.lean"
        path.write_text((HERE/"Split.lean").read_text()+(HERE/"Residue.lean").read_text()+
            "".join(f"\n#guard Split.residue {d} == {json.dumps(code[str(d)])}\n" for d in DIVISORS))
        return subprocess.run(["lean","-DwarningAsError=true",path],text=True,
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    valid = lean(programs)
    if valid.returncode or "sorryAx" in valid.stdout:
        raise ValueError(valid.stdout[:1000])
    for i,old,new in [(7,"-3","-4"),(8,"+ 3","+ 2"),(13,"-7","-8")]:
        incorrect = {k:v[:] for k,v in programs.items()}
        wrong = incorrect["143"]
        wrong[i] = wrong[i].replace(old,new)
        failed = lean(incorrect)
        if not failed.returncode or "error" not in failed.stdout or programs==incorrect:
            raise ValueError("Mutation not rejected")
    return valid.stdout


def review(data):
    with tempfile.TemporaryDirectory() as tmp:
        if data["inputs"]!=inputs() or data["proof"]!=proof(data["programs"], Path(tmp)):
            raise ValueError("Different input or theorem")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--candidate",required=True)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use new path")
    tree = WORK/args.candidate
    tools = tree/"target/release"
    def pins():
        return dict(**revision(tree),tools={k:digest(tools/k) for k in ("cairo-compile","sierra-compile")})
    data = dict(inputs=inputs(),compiler=pins(),programs={})
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        for d in DIVISORS:
            src,si,ca = [Path(tmp)/f"residue{d}.{ext}" for ext in ("cairo","sierra","casm")]
            src.write_text(source(d))
            subprocess.run([tools/"cairo-compile","-s",src,si],cwd=tree,env=ENV,check=True)
            subprocess.run([tools/"sierra-compile",si,ca],cwd=tree,env=ENV,check=True)
            data["programs"][str(d)] = ca.read_text().splitlines()
        data["proof"] = proof(data["programs"],Path(tmp))
    if pins()!=data["compiler"]:
        raise ValueError("Changed compiler")
    print(data["proof"])
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
