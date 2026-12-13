"""Validate all instructions of six complete programs with the Lean call interpreter."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from bench_returns import ENV, HERE, WORK, NAMES, digest, revision

CHECKED = ("direct","choice","chain","shared","full","effects")
LEAN = ("../proof/Arithmetic.lean", "../global/Merge.lean", "Returns.lean")
ARG = r"(?:\[(?:ap|fp) \+ -[1-9][0-9]*\]|[0-9]+)"
PUSH = re.compile(r"\[ap \+ 0\] = ("+ARG+r")(?: ([+*]) ("+ARG+r"))?, ap\+\+;")
BRANCH = re.compile(r"jmp rel ([1-9][0-9]*) if ("+ARG+r") != 0;")
CALL = re.compile(r"call rel ([1-9][0-9]*);")


def inputs():
    files = LEAN + ("Programs.lean", "translation.py", "bench_returns.py")
    return {n:digest(HERE/n) for n in files+tuple(name+".cairo" for name in NAMES)}


def arg(x):
    if x.isdecimal():
        return f"(.imm {x})"
    r,k = re.fullmatch(r"\[(ap|fp) \+ -([1-9][0-9]*)\]",x).groups()
    offset = int(k)-(1 if r=="ap" else 3)
    if offset < 0:
        raise ValueError(x)
    return f"(.{r} {offset})"


WRITE = re.compile("("+ARG+r") = \[("+ARG+r") \+ ([0-9]+)\];")


def decode(line, pointers):
    op,pc = line.split(" // ")
    if op == "ret;":
        return ".ret"
    if m := WRITE.fullmatch(op):
        return f".store {arg(m[1])} {arg(m[2])} {m[3]}"
    if m := PUSH.fullmatch(op):
        if pointers and m[2] == "+" and m[3].isdecimal():
            return f".advance {arg(m[1])} {m[3]}"
        if not m[2]:
            return ".push "+arg(m[1])
        return (".add " if m[2]=="+" else ".mul ")+arg(m[1])+" "+arg(m[3])
    if m := CALL.fullmatch(op):
        return ".call "+m[1]
    if m := BRANCH.fullmatch(op):
        return ".branch "+m[1]+" "+arg(m[2])
    raise ValueError(line)


def check(rows):
    assert set(rows) == set(NAMES)
    prefix = "\n".join((HERE/n).read_text() for n in LEAN)
    prefix += "\nset_option maxRecDepth 4096\nset_option maxHeartbeats 1200000\nnamespace Checked.Returns\n"
    suffix = "end Checked.Returns\n" + (HERE/"Programs.lean").read_text()
    mutations = dict(direct=(1,"rel 12","rel 13"), choice=(14,"rel 4","rel 2"),
                     chain=(16,"256","257"), shared=(5,"-3","-2"), full=(16,"-5","-4"),
                     effects=(21," + 1]", " + 0]"))
    # Exhibit a concrete typed counterexample for each corruption.
    counterexamples = """
example : runCode direct [5] ≠ some [65540,0,0] := by decide +kernel
example : runCode choice [1,4,2] ≠ some [65537,0,0] := by decide +kernel
example : runCode chain [3,2] ≠ some [770,0,0] := by decide +kernel
example : runCode shared [0,2] ≠ some [2,2,0] := by decide +kernel
example : runCode full [1,4,2] ≠ some [2,0,0] := by decide +kernel
example : execute (assemble effects 0) 3 4 32 0 [10,0,3,2] [] [] [] ≠
  some ([770,13,0,0],[(10,2),(11,3),(12,770)]) := by decide +kernel
end Checked.Returns
"""
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp)/"Check.lean"

        def run(bad):
            body = ""
            for name in CHECKED:
                lines = rows[name].copy()
                if bad:
                    i,old,new = mutations[name]
                    assert old in lines[i],(name,lines[i])
                    lines[i] = lines[i].replace(old,new)
                code = ", ".join(decode(line, name=="effects") for line in lines)
                body += f"def {name} : List Op := [{code}]\n"
                body += f"example : listing {name} = {json.dumps(lines)} := by decide +kernel\n"
            f.write_text(prefix+body+(counterexamples if bad else suffix))
            return subprocess.run(["lean","-DwarningAsError=true",f],text=True,timeout=150,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT)

        ok = run(False)
        if ok.returncode or "sorryAx" in ok.stdout:
            raise ValueError(ok.stdout[:2700])
        bad = run(True)
        if bad.returncode or "sorryAx" in bad.stdout:
            raise ValueError(bad.stdout[-2200:])
        assert all(f"Returns.{n}_ok' depends on axioms" in ok.stdout for n in CHECKED)
        return ok.stdout


def main(out):
    trees = {"A": WORK/"aggregate", "B": WORK/"returns"}

    def pins():
        return {a: dict(**revision(t), tools={n: digest(t/"target/release"/n)
                for n in ("cairo-compile", "sierra-compile")}) for a,t in trees.items()}

    data = dict(revisions=pins(), local=inputs(), programs={})
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        si, ca = Path(tmp)/"input.sierra", Path(tmp)/"output.casm"
        for arm, tree in trees.items():
            rows = data["programs"][arm] = {}
            for name in NAMES:
                tools = tree/"target/release"
                subprocess.run([tools/"cairo-compile", "-s", HERE/(name+".cairo"), si],
                               cwd=tree, env=ENV, check=True, timeout=90)
                subprocess.run([tools/"sierra-compile", si, ca], cwd=tree, check=True, timeout=90,
                               env=dict(ENV, PRINT_CASM_BYTECODE_OFFSETS="1"))
                rows[name] = ca.read_text().splitlines()
    data["proof"] = check(data["programs"]["B"])
    assert data["programs"]["A"]["unknown"] == data["programs"]["B"]["unknown"]
    assert data["local"] == inputs() and data["revisions"] == pins()
    with out.open("x") as f:
        json.dump(data, f, sort_keys=True, indent=2)
        f.write("\n")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    main(Path(sys.argv[1]))
