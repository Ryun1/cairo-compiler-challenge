"""Interleaved CLI-only compilation for release trees without assembler rlibs."""

import re
import subprocess
import tempfile
from pathlib import Path

from compare_user import digest
from host_runner import capture
from layouts import ensure


def check_images(data):
    ensure(data["capture"] == "cli", "unknown capture format")
    ensure(
        set(data["programs"])
        == set(data["names"])
        == set(data["revisions"])
        == {"A", "B"},
        "missing compiler",
    )
    samples = []
    for k in "ABBA":
        modules = data["programs"][k]
        names = data["names"][k]
        ensure(
            modules.keys() == names.keys() == data["inputs"].keys(), "missing modules"
        )
        samples.append([k, digest([modules, names])])
    ensure(samples == data["samples"], "compilation drift")


def compile_pair(left, right, programs):
    trees = {"A": left.resolve(), "B": right.resolve()}

    def revision():
        return {
            k: dict(
                **capture.revision(p),
                frontend=capture.digest(p / "target/release/cairo-compile"),
                backend=capture.digest(p / "target/release/sierra-compile"),
            )
            for k, p in trees.items()
        }

    d = {
        "capture": "cli",
        "machine": capture.host(),
        "inputs": programs,
        "revisions": revision(),
        "programs": {},
        "samples": [],
        "names": {},
    }
    with tempfile.TemporaryDirectory(dir=capture.WORK) as tmp:
        tmp = Path(tmp)
        numeric, named, text = [
            tmp / name for name in ("out.sierra", "named.sierra", "out.casm")
        ]
        for key in "ABBA":
            base = trees[key]
            release = base / "target/release"
            modules = {}
            labels = {}
            for name, source in programs.items():
                ensure(re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]*", name), "invalid module")
                src = tmp / (name + ".cairo")
                src.write_text(source)
                for options in [
                    [release / "cairo-compile", "-s", src, numeric],
                    [release / "cairo-compile", "-sr", src, named],
                    [release / "sierra-compile", numeric, text],
                ]:
                    subprocess.run(
                        options, cwd=base, env=capture.ENV, timeout=90, check=True
                    )
                sierra = numeric.read_text()
                ids = [
                    int(v)
                    for v in re.findall(r"^\[(\d+)\]@F\d+\(", sierra, re.MULTILINE)
                ]
                ensure(ids and len(ids) == len(set(ids)), "absent or ambiguous methods")
                modules[name] = {
                    "sierra": sierra,
                    "function_ids": ids,
                    "casm": text.read_text(),
                }
                labels[name] = named.read_text()
            ensure(
                d["programs"].setdefault(key, modules) == modules, "unstable compiler"
            )
            ensure(d["names"].setdefault(key, labels) == labels, "unstable labels")
            d["samples"].append([key, digest([modules, labels])])
    ensure(d["revisions"] == revision(), "changed compiler")
    check_images(d)
    return d
