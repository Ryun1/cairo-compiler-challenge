"""Bind two restricted arithmetic proofs to the exact compiled CASM templates."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from measure import HERE, WORK, ENV, digest, revision

NAMES = ("divide", "double")


def local():
    return {n:digest(HERE/n) for n in ("divide.cairo","double.cairo","Split.lean","split.py")}


def program(tree, tmp, name):
    tools = tree/"target/release"
    si,ca = tmp/(name+".sierra"),tmp/(name+".casm")
    subprocess.run([tools/"cairo-compile","-s",HERE/(name+".cairo"),si],cwd=tree,env=ENV,check=True)
    subprocess.run([tools/"sierra-compile",si,ca],cwd=tree,env=ENV,check=True)
    return ca.read_text().splitlines()


def proof(programs, tmp):
    def lean(first,second):
        path = tmp/"Check.lean"
        path.write_text((HERE/"Split.lean").read_text()+
            "\n#guard Split.one == "+json.dumps(first)+"\n#guard Split.two == "+json.dumps(second)+"\n")
        return subprocess.run(["lean","-DwarningAsError=true",path],text=True,
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    first,second = [programs[n] for n in NAMES]
    valid = lean(first,second)
    if valid.returncode or "sorryAx" in valid.stdout:
        raise ValueError(valid.stdout[:1000])
    for i,old,new in [(4,"+ 2","+ 1"),(13,"-8","-7"),(-2,"-11","-10")]:
        changed = second.copy()
        changed[i] = changed[i].replace(old,new)
        bad = lean(first,changed)
        if not bad.returncode or "error" not in bad.stdout or changed==second:
            raise ValueError("Mutation was not rejected")
    return valid.stdout


def review(data):
    with tempfile.TemporaryDirectory() as tmp:
        if data["local"]!=local() or data["proof"]!=proof(data["programs"], Path(tmp)):
            raise ValueError("Different code or theorem")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--candidate",required=True)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use new filename")
    tree = WORK/args.candidate
    def pins():
        return dict(**revision(tree),tools={k:digest(tree/"target/release"/k)
                   for k in ("cairo-compile","sierra-compile")})
    data = dict(local=local(),compiler=pins())
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        data["programs"] = {n:program(tree,Path(tmp),n) for n in NAMES}
        data["proof"] = proof(data["programs"],Path(tmp))
    if data["compiler"]!=pins():
        raise ValueError("Compiler changed")
    print(data["proof"])
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
