"""Pin the two compiler checkouts and all numeric and named Sierra module captures."""

import gzip
import json
import subprocess
import tempfile
from pathlib import Path

from reservations import HERE, earlier, sources

A = earlier.B
B = ("correlated", "f23f9cc70fdbdd4ecb5fc77302541bb16705e81d")
collect = earlier.collect
capture = earlier.capture
require = earlier.require
OUTPUT = HERE / "images.json.gz"
TEMP = capture.WORK / "correlatedcasmrun"


def verify(data, extended):
    collect.verify(data, A, B, sources(extended))
    require(
        data["bindings"] == [collect.sample(arm, data["names"][arm]) for arm in "AB"],
        "binding drift",
    )


def build(extended):
    data = collect.build(A, B, sources(extended))
    data["names"] = {}
    TEMP.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        for arm, pin in zip("AB", (A, B), strict=True):
            tree = capture.WORK / pin[0]
            cli = tree / "target/release/cairo-compile"
            data["names"][arm] = {}
            for module, text in data["inputs"].items():
                src = Path(tmp) / (module + ".cairo")
                src.write_text(text)
                out = src.with_suffix(".sierra")
                subprocess.run(
                    [cli, "-sr", src, out],
                    cwd=tree,
                    env=capture.ENV,
                    timeout=90,
                    check=True,
                )
                data["names"][arm][module] = out.read_text()
            require(
                capture.digest(cli) == data["revisions"][arm]["frontend"],
                "frontend drift",
            )
    data["bindings"] = [collect.sample(k, data["names"][k]) for k in "AB"]
    verify(data, extended)
    return data


def read(extended=False):
    data = json.loads(gzip.decompress(output(extended).read_bytes()))
    verify(data, extended)
    return data


def output(extended):
    return HERE / "clearing.json.gz" if extended else OUTPUT


def run(extended):
    data = build(extended)
    if output(extended).exists():
        archived = read(extended)
        for key in data.keys() - {"machine"}:
            require(data[key] == archived[key], "changed " + key)
    else:
        with output(extended).open("xb") as out:
            out.write(
                gzip.compress(
                    json.dumps(data, sort_keys=True, separators=(",", ":")).encode(),
                    mtime=0,
                )
            )


if __name__ == "__main__":
    for extended in [False, True]:
        run(extended)
