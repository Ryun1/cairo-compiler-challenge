"""Recompile and interpret the observed caller and callee under the four layouts."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from bench_products import HERE, WORK, ENV, NAMES, PACKETS, digest, revision
sys.path.insert(0, str(HERE.parent/"calls"))
from translate import section, reachable

LEAN = ("../proof/Arithmetic.lean", "../calls/Call.lean", "Field.lean", "Product.lean")


def inputs():
    names = LEAN + ("../calls/translate.py", "bench_products.py", "translation.py")
    return {p: digest(HERE/p) for p in names + tuple(n+".cairo" for n in NAMES)}


def prove(name, outer, inner, target):
    spec, lemma = ("fieldSpec", "fieldSafe") if name in ("felt", "flat") else ("spec", "safe")
    return f"""
namespace Case_{name}
{section("outer", outer)}
{section("inner", inner)}
theorem result (a c : Fin 256) (b d : Fin 65536) :
    entry [d.val,c.val,b.val,a.val] {target} inner 0 outer [] =
      {spec} a.val b.val c.val d.val := by
  have ha : a.val < 65536 := by omega
  have hc : c.val < 65536 := by omega
  unfold {spec}
  rw [{lemma} ha b.isLt, {lemma} ha hc, {lemma} ha d.isLt, {lemma} b.isLt hc,
      {lemma} b.isLt d.isLt, {lemma} hc d.isLt]
  rfl
#print axioms result
end Case_{name}
"""


def instructions(lines):
    # Wide unused helpers can have multiline hints with Python // inside.
    # Retain each hint as a single marker. The decoder rejects any hint
    # in a reachable section, including one at the call destination.
    it = iter(lines)
    for line in it:
        if line == "%{":
            parts = [line]
            for part in it:
                if " // " in part and part.split(" // ")[-1].isdigit():
                    raise ValueError("Instruction inside hint")
                parts.append(part)
                if part == "%}":
                    break
            else:
                raise ValueError("Unclosed hint")
            line = "\n".join(parts)
        yield line


def check(rows):
    assert set(rows) == set(NAMES)
    prefix = "import Std\n" + "\n".join((HERE/p).read_text().removeprefix("import Std\n") for p in LEAN)
    prefix += "\nopen Checked Checked.Calls\nset_option maxRecDepth 4096\n"
    good = bad = ""
    for name in PACKETS:
        outer, inner, target = reachable(list(instructions(rows[name])))
        good += prove(name, outer, inner, target)
        if name == "nested":
            # Exchange real argument positions without changing the input types.
            outer[0] = outer[0].replace("-6", "-4")
            outer[2] = outer[2].replace("-4", "-6")
        elif name == "fixed":
            inner[0] = inner[0].replace("-5", "-4")
        elif name == "felt":
            outer[4] = outer[4].replace(f"rel {target-4}", f"rel {target-3}")
        else:
            inner[6] = inner[6].replace("= 0", "= 1")
        bad += prove(name, outer, inner, target)
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)/"Check.lean"

        def run(body):
            path.write_text(prefix + body)
            return subprocess.run(["lean", "-DwarningAsError=true", path], text=True,
                                  timeout=90, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

        ok = run(good)
        if ok.returncode or "sorryAx" in ok.stdout or not all(f"Case_{n}.result" in ok.stdout for n in PACKETS):
            raise ValueError(ok.stdout[-2000:])
        err = run(bad)
        assert err.returncode and err.stdout.count("error:") == len(PACKETS), err.stdout[-1600:]
        assert err.stdout.count("Tactic `rfl` failed") == len(PACKETS), err.stdout[-1600:]
        return ok.stdout


def main(out):
    trees = {"A": WORK/"lift", "B": WORK/"aggregate"}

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
    assert data["programs"]["A"]["changing"] == data["programs"]["B"]["changing"]
    assert data["local"] == inputs() and data["revisions"] == pins()
    with out.open("x") as f:
        json.dump(data, f, sort_keys=True, indent=2)
        f.write("\n")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    main(Path(sys.argv[1]))
