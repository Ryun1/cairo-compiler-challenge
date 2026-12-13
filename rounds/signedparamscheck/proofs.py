"""Lean kernel checks for every wrapper and all arithmetic in the pure variants."""

import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from entries import HERE, TEMP

FILES = (
    "signed/Signed.lean",
    "signedmul/Product.lean",
    "signedcheck/Encoding.lean",
    "signedcheck/Templates.lean",
    "signedparamscheck/Compute.lean",
)


def check_lines(source, names):
    TEMP.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=TEMP) as tmp:
        path = Path(tmp) / "Images.lean"
        path.write_text(source)
        run = subprocess.run(
            ["lean", "-M2500", "-j2", "-DwarningAsError=true", path],
            capture_output=True,
            text=True,
            timeout=90,
            check=False,
        )
        if run.returncode:
            pos = max(0, run.stdout.find("error:") - 35)
            raise ValueError(run.stdout[pos : pos + 1300] + run.stderr[:500])
        printed = set()
        for line in run.stdout.splitlines():
            if m := re.fullmatch(r"'(.*)' does not depend on any axioms", line):
                printed.add(m[1])
                continue
            m = re.fullmatch(r"'(.*)' depends on axioms: \[(.*)\]", line)
            if not m or not set(m[2].split(", ")) <= {
                "propext",
                "Classical.choice",
                "Quot.sound",
            }:
                raise ValueError("unrecognized axiom")
            printed.add(m[1])
        if names - printed:
            raise ValueError(f"missing theorem {names - printed}")


def prove(pairs):
    lines = [(HERE.parent / f).read_text() for f in FILES] + ["open Params"]
    names = {"Params.sound", "Params.outputs", "Params.solve", "Params.cancels"}
    wrappers = body_words = 0
    for key, a, b in pairs:
        for arm, image in zip("AB", (a, b), strict=True):
            for role, f in image.blocks.items():
                if role not in ("apply", "original"):
                    continue
                target = image.blocks[f.targets[0]]
                lemma = f"wrap_{key}_{role}_{arm}"
                lines.append(
                    f"theorem {lemma} : wrapper {f.start} {target.start} {str(f.rc).lower()} = {f.body} := by decide +kernel\n#print axioms {lemma}"
                )
                names.add(lemma)
                wrappers += 1
        if not b.variant or b.partial:
            continue
        f = b.blocks["special"]
        n = 1 << (b.widths[0] - 1)
        h = 1 << (b.width - 1)
        lemma = "body_" + key
        lines.append(
            f"theorem {lemma} : certify {h} {n} {str(b.width != 128).lower()} {f.body} = true := by decide +kernel\n#print axioms {lemma}"
        )
        names.add(lemma)
        body_words += len(f.body)
    check_lines("\n".join(lines) + "\n", names)
    return {"wrappers": wrappers, "pure_words": body_words}
