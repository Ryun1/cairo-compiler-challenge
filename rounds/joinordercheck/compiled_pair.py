"""Generate interleaved images and bind numeric entry points to named Sierra."""

import gzip
import json
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "ordercheck"))
from capture_order import capture, collect, require


@dataclass(frozen=True)
class Compilation:
    baseline: tuple[str, str]
    candidate: tuple[str, str]
    inputs: dict[str, str]
    output: Path

    def verify(self, d):
        collect.verify(d, self.baseline, self.candidate, self.inputs)
        require(
            d["names_receipt"] == [collect.sample(k, d["names"][k]) for k in "AB"],
            "method labels",
        )
        for arm in "AB":
            require(d["names"][arm].keys() == self.inputs.keys(), "missing names")

    def read(self):
        data = json.loads(gzip.decompress(self.output.read_bytes()))
        self.verify(data)
        return data

    def build(self):
        for module in self.inputs:
            require(re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]*", module), "invalid module")
        data = collect.build(self.baseline, self.candidate, self.inputs)
        data["names"] = {}
        with tempfile.TemporaryDirectory(dir=capture.WORK) as tmp:
            for arm, pin in zip("AB", (self.baseline, self.candidate), strict=True):
                tree = capture.WORK / pin[0]
                cli = tree / "target/release/cairo-compile"
                data["names"][arm] = {}
                for name, text in self.inputs.items():
                    src = Path(tmp) / (name + ".cairo")
                    dst = src.with_suffix(".sierra")
                    src.write_text(text)
                    subprocess.run(
                        [cli, "-sr", src, dst],
                        cwd=tree,
                        env=capture.ENV,
                        timeout=90,
                        check=True,
                    )
                    data["names"][arm][name] = dst.read_text()
                require(
                    capture.digest(cli) == data["revisions"][arm]["frontend"],
                    "frontend drift",
                )
        data["names_receipt"] = [collect.sample(k, data["names"][k]) for k in "AB"]
        self.verify(data)
        if self.output.exists():
            previous = self.read()
            for k in data.keys() - {"machine"}:
                require(previous[k] == data[k], "drift " + k)
        else:
            with self.output.open("xb") as fh:
                fh.write(
                    gzip.compress(
                        json.dumps(
                            data, sort_keys=True, separators=(",", ":")
                        ).encode(),
                        mtime=0,
                    )
                )
        return data


def image(d, arm, key):
    return dict(d["programs"][arm][key], named=d["names"][arm][key])
