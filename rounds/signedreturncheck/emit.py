"""Generate kernel checks over the exact candidate words."""

import re
import subprocess
import tempfile
from itertools import product
from pathlib import Path

from snapshots import TEMP

HERE = Path(__file__).resolve().parent
FILES = (
    "signed/Signed.lean",
    "signedmul/Product.lean",
    "signedcheck/Encoding.lean",
    "signedcheck/Templates.lean",
    "signedreturncheck/Returns.lean",
)


def goals(kind):
    if kind == "calc":
        for p, q in product((0, 1), repeat=2):
            yield f"weight {{word}} {p} {q} = some (pair (selection {p}) (conditional {p} {q}))"
    elif kind == "read":
        for p in (0, 1):
            yield f"logged {{word}} {p} = some (withLog (observed {p}))"
    elif kind == "quote":
        for c in range(4):
            yield f"quote {{word}} {c} = some (rate (annual {c}))"


def prove(images):
    lines = [(HERE.parent / f).read_text() for f in FILES] + ["open Ret"]
    mandatory = {"Ret.selector", "Ret.branches", "Ret.annualRange", "Ret.product"}
    paths = word_count = 0
    for image in images:
        if not image.changed:
            continue
        n = 1 << (image.w - 1)
        h = 1 << (image.k - 1)
        name = image.name
        bound = f"edge_{name}"
        mandatory.add(bound)
        lines.append(
            f"theorem {bound} : (12:Int)<{n} ∧ ({n}:Int)*{n}<{h} := by decide +kernel\n#print axioms {bound}"
        )
        alias = f"image_{name}"
        lines.append(f"def {alias} : Checked.Signed.Words := {image.words}")
        word_count += len(image.words)
        for i, goal in enumerate(goals(image.kind)):
            lemma = f"run_{name}_{i}"
            mandatory.add(lemma)
            lines.append(
                f"theorem {lemma} : {goal.format(word=alias)} := by decide +kernel\n#print axioms {lemma}"
            )
            paths += 1
    TEMP.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TEMP) as temp:
        f = Path(temp) / "Check.lean"
        f.write_text("\n".join(lines) + "\n")
        result = subprocess.run(
            ["lean", "-M2500", "-j2", "-DwarningAsError=true", f],
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        if result.returncode:
            pos = max(0, result.stdout.find("error") - 40)
            raise ValueError(result.stdout[pos : pos + 1300] + result.stderr[:400])
        seen = set()
        for line in result.stdout.splitlines():
            if m := re.fullmatch(r"'(.*)' does not depend on any axioms", line):
                seen.add(m[1])
                continue
            m = re.fullmatch(r"'(.*)' depends on axioms: \[(.*)\]", line)
            if not m or not set(m[2].split(", ")) <= {
                "propext",
                "Classical.choice",
                "Quot.sound",
            }:
                raise ValueError("unrecognized axiom")
            seen.add(m[1])
        if mandatory - seen:
            raise ValueError(f"missing proofs {mandatory - seen}")
    return {"paths": paths, "image_words": word_count}
