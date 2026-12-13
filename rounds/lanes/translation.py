"""Bind the arithmetic proof to the full listing of the exported split function."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from bench_lanes import HERE, WORK, ENV, digest, revision

PROOFS = ("Lanes.lean", "Listing.lean")


def inputs():
    return {name: digest(HERE/name) for name in (*PROOFS, "translation.py", "paired.cairo", "pair.cairo")}


def check(lines):
    source = "\n".join((HERE/name).read_text() for name in PROOFS)
    assert len(lines) == 41
    cases = [(lines, "=")]
    for i, old, new in [(0, "-3", "-4"), (3, "815,", "814,"), (6, "65535", "65534"),
                        (26, "4480", "4481"), (27, "51616", "51615"), (29, "840", "839"),
                        (33, "-3", "-2"), (38, "-7", "-6")]:
        bad = lines.copy()
        assert old in bad[i]
        bad[i] = bad[i].replace(old, new)
        cases.append((bad, "≠"))
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"Check.lean"
        for code, op in cases:
            source += f"\nexample : Lanes.listing {op} {json.dumps(code)} := by decide +kernel\n"
        path.write_text(source)
        result = subprocess.run(["lean", "-DwarningAsError=true", path],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, timeout=240)
        if result.returncode:
            raise ValueError(result.stdout[:1600])
        assert "sorryAx" not in result.stdout and "_native" not in result.stdout
        for name in ("permute", "reverse_pair", "bytes", "split", "paired", "exists_unique"):
            assert f"Lanes.{name}' depends on axioms" in result.stdout
        return result.stdout


def main(out):
    trees = {"A": WORK/"returns", "B": WORK/"lanes"}

    def pins():
        return {arm: dict(**revision(t), tools={n:digest(t/"target/release"/n)
                for n in ("cairo-compile", "sierra-compile")}) for arm,t in trees.items()}

    data = dict(local=inputs(), revisions=pins(), programs={})
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        si, ca = Path(tmp)/"fixture.sierra", Path(tmp)/"fixture.casm"
        for arm in "ABBA":
            t = trees[arm]
            tools = t/"target/release"
            sample = {}
            for name in ("paired", "pair"):
                subprocess.run([tools/"cairo-compile","-s",HERE/(name+".cairo"),si],
                               check=True,cwd=t,env=ENV,timeout=120)
                subprocess.run([tools/"sierra-compile",si,ca],check=True,cwd=t,env=ENV,timeout=120)
                sample[name] = ca.read_text().splitlines()
            assert sample == data["programs"].setdefault(arm, sample)
    data["proof"] = check(data["programs"]["B"]["paired"])
    assert pins() == data["revisions"] and inputs() == data["local"]
    with out.open("x") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    main(Path(sys.argv[1]))
