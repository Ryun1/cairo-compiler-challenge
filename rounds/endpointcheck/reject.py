"""Confirm the Sierra registry rejects a trim that leaves a second bad value."""

import json
import subprocess
import tempfile
from pathlib import Path

from programs import HERE, TEMP, TREE, capture, program

OUT = HERE / "rejected.json"


def bad(k, low):
    h = 1 << (k - 1)
    s = program("dec" if low else "inc", k, True)
    for name in ("Good", "Sum"):
        a, b = (
            (-h - int(name == "Sum"), h - 1) if low else (-h, h - int(name == "Good"))
        )
        c, d = (a - 1, b) if low else (a, b + 1)
        s = s.replace(
            f"{name} = BoundedInt<{a}, {b}>", f"{name} = BoundedInt<{c}, {d}>"
        )
    return s.replace("Bit = BoundedInt<0, 1>", "Bit = BoundedInt<0, 2>")


def cases():
    return {
        ("low" if low else "high") + f"_{k}": bad(k, low)
        for k in (8, 16, 32, 64, 128)
        for low in (False, True)
    }


def run():
    TEMP.mkdir(exist_ok=True)
    cli = TREE / "target/release/sierra-compile"
    result = {"cli": capture.digest(cli), "inputs": cases(), "errors": {}}
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        f = Path(tmp) / "p.sierra"
        for key, s in result["inputs"].items():
            f.write_text(s)
            p = subprocess.run(
                [cli, f, Path(tmp) / "p.casm"],
                env=capture.ENV,
                cwd=TREE,
                text=True,
                capture_output=True,
                check=False,
            )
            if (
                p.returncode != 1
                or "Could not specialize libfunc `upcast`" not in p.stderr
            ):
                raise ValueError("missing type rejection")
            result["errors"][key] = p.stderr
    return result


if __name__ == "__main__":
    d = run()
    with OUT.open("x") as fp:
        json.dump(d, fp, sort_keys=True, indent=1)
        fp.write("\n")
