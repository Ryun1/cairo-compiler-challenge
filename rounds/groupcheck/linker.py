"""Find exactly the release artifacts used by an existing cairo-compile."""

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "translation"))
from capture import ENV, WORK, digest

TREE = WORK / "batching"
TEMP = WORK / "groupcheckrun"
RELEASE = TREE / "target/release"


def driver(binary):
    deps = RELEASE / "deps"
    meta = RELEASE / ".fingerprint"
    checksum = digest(RELEASE / "cairo-compile")
    [cli] = [
        p
        for p in deps.glob("cairo_compile-*")
        if not p.suffix and digest(p) == checksum
    ]
    owners = {"cli": meta / cli.name.replace("_", "-") / "bin-cairo-compile.json"}
    command = [
        "rustc",
        "--edition=2024",
        "-O",
        "-C",
        "overflow-checks=yes",
        "-L",
        "dependency=" + str(deps),
    ]
    pins = {}
    for parent, lib in [
        ("cli", "compiler"),
        ("compiler", "filesystem"),
        ("compiler", "lowering"),
        ("compiler", "sierra_generator"),
        ("lowering", "debug"),
    ]:
        name = "cairo_lang_" + lib
        [value] = [
            v
            for _, n, _, v in json.loads(owners[parent].read_text())["deps"]
            if n == name
        ]
        key = value.to_bytes(8, "little").hex()
        [matched] = [
            p
            for p in meta.glob(name.replace("_", "-") + "-*/lib-" + name)
            if p.read_text() == key
        ]
        owners[lib] = matched.with_suffix(".json")
        artifact = deps / (
            "lib" + name + "-" + matched.parent.name.split("-")[-1] + ".rlib"
        )
        command.extend(["--extern", name + "=" + str(artifact)])
        pins[name] = digest(artifact)
    subprocess.run(
        [*command, HERE / "driver.rs", "-o", binary], cwd=TREE, env=ENV, check=True
    )
    return pins
