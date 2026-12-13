"""Check the emitted candidate listings, including all offsets and hint text."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from bench_lift import CASES, HERE
from measure import ENV, WORK, digest, revision

LEAN = ("../proof/Arithmetic.lean", "../proof/Product.lean", "../proof/Composition.lean",
        "../fusion/Fusion.lean", "../flow/Split.lean", "Field.lean", "Emit.lean")
TEMPLATES = {
    "pack": "render (pack (2^32) ++ ret)",
    "pair": "render (pack (2^64) ++ ret)",
    "words": "render words",
    "partial": "partialCode (pack 17)",
    "merge": "Lift.join",
    "residue": "residueCode combine",
    "diff": "render diff",
    "product": "render product",
}
MUTATIONS = (("pack", 0, "4294967296", "4294967297"), ("pair", 1, "-4", "-3"),
             ("merge", 0, "jmp rel 6", "jmp rel 5"), ("partial", 6, "rel 11", "rel 10"),
             ("residue", 15, "-8", "-7"), ("partial", 2, "<=", "<"))


def inputs():
    files = LEAN + ("bench_lift.py", "translation.py") + tuple(n+".cairo" for n in CASES)
    return {f: digest(HERE/f) for f in files}


def check(rows):
    assert set(rows) == set(CASES) == set(TEMPLATES)
    prefix = "import Std\n" + "\n".join((HERE/f).read_text().removeprefix("import Std\n") for f in LEAN)
    prefix += "\nnamespace Lift\n"
    for w in (32, 64):
        prefix += f"""
example (a b : Nat) (ha : a < 2^{w}) (hb : b < 2^{w}) :
    run [b,a] [] (pack (2^{w}) ++ ret) = some [a+b*2^{w},0,0] ∧
    a+b*2^{w} < 2^{2*w} := by
  exact ⟨pack_ok a b _ (by unfold R; omega), by omega⟩
"""

    def eq(name, lines):
        return f"example : {TEMPLATES[name]} = {json.dumps(lines)} := by decide +kernel\n"

    with tempfile.TemporaryDirectory() as d:
        path = Path(d)/"Check.lean"

        def run(body):
            path.write_text(prefix + body + "end Lift\n")
            return subprocess.run(["lean", "-DwarningAsError=true", path], text=True,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)

        ok = run("".join(eq(n, rows[n]) for n in CASES))
        if ok.returncode or "sorryAx" in ok.stdout or "Lift.combine_ok" not in ok.stdout:
            raise ValueError(ok.stdout[-2300:])
        bad = ""
        for name, i, old, new in MUTATIONS:
            lines = rows[name].copy()
            assert old in lines[i]
            lines[i] = lines[i].replace(old, new)
            bad += eq(name, lines)
        fail = run(bad)
        assert fail.returncode and fail.stdout.count("Tactic `decide` proved that the proposition") == len(MUTATIONS), fail.stdout[-1200:]
        return ok.stdout


def main(out):
    trees = {"A": WORK/"fusion", "B": WORK/"lift"}

    def pins():
        return {a: dict(**revision(t), tools={n: digest(t/"target/release"/n)
                for n in ("cairo-compile", "sierra-compile")}) for a, t in trees.items()}

    result = dict(revisions=pins(), local=inputs(), programs={})
    for a, t in trees.items():
        rows = result["programs"][a] = {}
        for name in CASES:
            with tempfile.TemporaryDirectory(dir=WORK) as d:
                si, ca = Path(d)/"out.sierra", Path(d)/"out.casm"
                for tool, args in [("cairo-compile", ["-s", HERE/(name+".cairo"), si]),
                                   ("sierra-compile", [si, ca])]:
                    subprocess.run([t/"target/release"/tool, *args], cwd=t, env=ENV, check=True, timeout=120)
                rows[name] = ca.read_text().splitlines()
    result["proof"] = check(result["programs"]["B"])
    assert pins() == result["revisions"] and result["local"] == inputs()
    with out.open("x") as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    main(Path(sys.argv[1]))
