"""Capture unchanged and grouped programs, including the two lowering stages."""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from cases import sources
from graph import require
from linker import ENV, HERE, RELEASE, TEMP, TREE, digest, driver

TAIL = HERE.parent / "tailproof"
sys.path.insert(0, str(TAIL))
import capture
import collect
import program

parse = program.parse

COMMIT = "c4c01eb97f153816e31eaa8d4cbc4b36dc5f440a"
ORDER = "124421"
FILES = (
    "receipt.py",
    "linker.py",
    "driver.rs",
    "cases.py",
    "../language/workloads.cairo",
    "../tailproof/assemble.rs",
    "../tailproof/collect.py",
    "../translation/capture.py",
    "../flow/measure.py",
)


def pins():
    rev = capture.revision(TREE)
    require(rev["commit"] == COMMIT, "compiler drift")
    return dict(
        **rev,
        frontend=digest(RELEASE / "cairo-compile"),
        backend=digest(RELEASE / "sierra-compile"),
    )


def files():
    return {name: digest(HERE / name) for name in FILES}


def one(root, policy, name, text):
    src = root / (name + ".cairo")
    src.write_text(text)

    def run(*command):
        return subprocess.run(
            command,
            cwd=TREE,
            env=ENV,
            check=True,
            text=True,
            capture_output=True,
            timeout=90,
        )

    output = run(root / "driver", policy, src)
    artifact = src.with_suffix(".sierra")
    artifact.write_text(output.stdout)
    built = run(root / "extract", artifact)
    program = collect.parse(output.stdout, built.stdout, built.stderr)
    program["units"] = output.stderr
    asm = src.with_suffix(".casm")
    run(RELEASE / "sierra-compile", artifact, asm)
    require(program["casm"] == asm.read_text(), "backend CLI mismatch")
    if policy == "1":
        default = src.with_suffix(".default.sierra")
        run(RELEASE / "cairo-compile", "-s", src, default)
        require(
            collect.alpha(output.stdout) == collect.alpha(default.read_text()),
            "default Sierra",
        )
        run(RELEASE / "sierra-compile", default, asm)
        require(program["casm"] == asm.read_text(), "default CASM mismatch")
        program["default_sha256"] = digest(default)
    return program


def sample(policy, group):
    raw = json.dumps(group, sort_keys=True).encode()
    return {"policy": policy, "sha256": hashlib.sha256(raw).hexdigest()}


def capture_all():
    TEMP.mkdir(parents=True, exist_ok=True)
    data = {
        "revision": pins(),
        "machine": capture.host(),
        "sources": files(),
        "cases": sources(),
        "samples": [],
        "programs": {},
    }
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        root = Path(tmp)
        data["libraries"] = driver(root / "driver")
        with patch.object(capture, "HERE", TAIL):
            data["libraries"].update(capture.link(TREE, root / "extract"))
        for policy in ORDER:
            group = {k: one(root, policy, k, v) for k, v in data["cases"].items()}
            require(
                group == data["programs"].setdefault(policy, group), "unstable sample"
            )
            report = sample(policy, group)
            data["samples"].append(report)
            print(report, flush=True)
    require(data["revision"] == pins(), "compiler changed")
    return data


if __name__ == "__main__":
    path = Path(sys.argv[1])
    require(not path.exists(), "fresh output path required")
    receipt = capture_all()
    with path.open("x") as stream:
        json.dump(receipt, stream, sort_keys=True, indent=0, separators=(",", ":"))
        stream.write("\n")
