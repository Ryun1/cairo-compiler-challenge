"""Check the complete CASM text, including the reordered arithmetic prefix."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from fixtures import HERE, GRAPHS, WIDTHS, fixture
from measure import ENV, WORK, digest, revision

FILES = ("Region.lean", "../fusion/Fusion.lean", "../fusion/Emit.lean", "Emit.lean")
CASES = [(g, w) for g in GRAPHS for w in WIDTHS]
REG = r"\[([af]p) \+ -(\d+)\]"
INS = re.compile(r"\[ap \+ 0\] = "+REG+r" \+ "+REG+r", ap\+\+;")


def sources():
    return {n:digest(HERE/n) for n in (*FILES, "translation.py", "fixtures.py")}


def decode(lines, arity, count):
    code = []
    for step,text in enumerate(lines[:count]):
        m = INS.fullmatch(text)
        if m is None:
            raise ValueError(f"Unknown add-and-push instruction {text!r}")
        row = []
        for reg, offset in (m.groups()[:2],m.groups()[2:]):
            if reg == "fp":
                i = arity + 2 - int(offset)
                if not 0<=i<arity:
                    raise ValueError("Expected a source operand")
            else:
                i = arity + step - int(offset)
                if not arity<=i<arity+step:
                    raise ValueError("Expected a previous arithmetic result")
            row.append(i)
        code.append(tuple(row))
    if len(code)!=count:
        raise ValueError("Missing arithmetic instructions")
    return code


def lean_source():
    files = []
    for name in FILES:
        body = (HERE/name).read_text()
        files.append(body.removeprefix("import Std\n"))
    return "import Std\n"+"\n".join(files)+"\nnamespace Region\n"


def checks(programs):
    if set(programs)!={f"{g}_{w}" for g,w in CASES}:
        raise ValueError("Incomplete program set")
    prefix = lean_source()
    proofs = []
    negative = []
    for graph,w in CASES:
        n,source = GRAPHS[graph]
        lines = programs[f"{graph}_{w}"]
        code = decode(lines,n,len(source))
        args = " ".join(f"x{i}" for i in range(n))
        inputs = "["+",".join(args.split())+"]"
        hyps = " ".join(f"(h{i}:x{i} < 2^{w})" for i in range(n))
        proofs.append(f"""example : defined {n} {list(source)} && defined {n} {code} := by decide +kernel
example : render {w} {n} {code} = {json.dumps(lines)} := by decide +kernel
example ({args} : Nat) {hyps} :
    same {w} {inputs} {list(source)} {code} := by
  simp [same, run, result, bounded, R]
  omega
""")
        # Change an actual input to another valid one, preserving arity,
        # operation count, final cast, stack discipline and range-check cost.
        modified = list(lines)
        i,j = code[0]
        modified[0] = modified[0].replace(f"[fp + -{n+2-i}]",f"[fp + -{n+2-j}]")
        corrupt = decode(modified,n,len(source))
        vector = [int(k==i) for k in range(n)]
        negative.append(f"""example : result (run {vector} {list(source)}) =
    result (run {vector} {corrupt}) := by decide +kernel
""")
        # Independently mutate the branch hint, target, range-check slot,
        # result cell and panic payload in one representative program.
        if graph=="shared" and w==32:
            for row,old,new in ((0,"<=","<"),(1,"7","8"),(3,"+ 0]","+ 1]"),
                                (11,"-14","-13"),(19,"748279","748278")):
                modified = list(lines)
                at = len(code)+row
                if old not in lines[at]:
                    raise ValueError(f"Missing mutation site {row}: {lines[at]}")
                modified[at] = lines[at].replace(old,new)
                negative.append(f"""example : render {w} {n} {code} =
    {json.dumps(modified)} := by decide +kernel
""")
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp)/"Validate.lean"
        def run(items):
            file.write_text(prefix+"\n".join(items)+"\nend Region\n")
            return subprocess.run(["lean","-DwarningAsError=true",file],text=True,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240)
        ok = run(proofs)
        if ok.returncode or "sorryAx" in ok.stdout or "Region.sound_complete" not in ok.stdout:
            raise ValueError(ok.stdout[:3000])
        bad = run(negative)
        marker = "Tactic `decide` proved that the proposition"
        if bad.returncode==0 or bad.stdout.count(marker)!=len(negative):
            raise ValueError(bad.stdout[:1500])
        return dict(axioms=ok.stdout,programs=len(proofs),rejections=len(negative))


def rebuild():
    tree=WORK/"regions"
    def pins():
        return dict(**revision(tree),tools={name:digest(tree/"target/release"/name)
                                            for name in ("cairo-compile","sierra-compile")})
    data = dict(compiler=pins(),sources=sources(),programs={})
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        for g,w in CASES:
            key = f"{g}_{w}"
            file = root/(key+".cairo")
            file.write_text(fixture(g,w))
            si,ca=root/"out.sierra",root/"out.casm"
            for args in [["cairo-compile","-s",file,si],["sierra-compile",si,ca]]:
                subprocess.run([tree/"target/release"/args[0],*args[1:]],cwd=tree,
                               env=ENV,check=True,timeout=120)
            data["programs"][key]=ca.read_text().splitlines()
    data["proof"]=checks(data["programs"])
    if pins()!=data["compiler"] or data["sources"]!=sources():
        raise ValueError("Changed source or tools")
    return data


def review(data):
    if data["sources"]!=sources() or data["proof"]!=checks(data["programs"]):
        raise ValueError("Changed proof or translation")
    print("Validated",data["proof"]["programs"],"CASM listings and rejected",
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
                raise ValueError("Rebuilt listing differs")
            print("Rebuilt all CASM listings and proofs")
        else:
            review(data)
