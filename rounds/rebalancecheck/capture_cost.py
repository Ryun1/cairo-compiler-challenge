"""Replay the exact earlier cases and add independent, typed coefficient challenges."""

import gzip
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "crestcheck"))
import accounts

import receipts
from receipts import capture, collect, require

A = receipts.B
B = ("rebalance", "f5e8d02bf615d7dbdc5b911b15cce22f0c5cb2cf")
OUTPUT = HERE / "images.json.gz"
TEMP = capture.WORK / "rebalancecheckrun"
EXTRA = {
    "gone": ("+a", "+255", "-a", "+255"),
    "undo": ("-b", "-257", "+b", "-257"),
    "both": ("+a", "+b", "+258", "-a", "+259", "-b", "+261"),
    "distinct": ("+a", "+b", "+258", "-a", "+259", "-a", "+261"),
    "negative": ("-a", "-255", "+b", "-a", "-a", "-255"),
    "positive": ("+a", "+255", "-b", "+a", "+a", "+255"),
    "square": ("+255", "-a", "+256", "-b", "+257", "-b", "+258", "-a", "+259"),
    "falsepeak": ("+254", "-b", "+256", "-b", "+258", "-a", "+257"),
}


def groups():
    modules = accounts.groups()
    for cases in list(modules.values()):
        ty = cases[0].ty
        modules["prices_" + ty] = [
            accounts.Case(name, cases[0].signed, cases[0].width, amounts)
            for name, amounts in EXTRA.items()
        ]
    return modules


def sources():
    original = accounts.sources()
    for key, cases in groups().items():
        if key not in original:
            original[key] = "\n".join(c.source() for c in cases)
    return original


def verify(data):
    collect.verify(data, A, B, sources())
    prior = receipts.read()
    for name, p in prior["programs"]["B"].items():
        raw = data["programs"]["A"][name]
        require(
            dict(raw, named=data["names"]["A"][name]) == p,
            "previous image changed " + name,
        )
    require(
        data["bindings"] == [collect.sample(k, data["names"][k]) for k in "AB"],
        "entry drift",
    )


def build():
    data = collect.build(A, B, sources())
    data["names"] = {}
    TEMP.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        t = Path(tmp)
        for k, pin in zip("AB", (A, B), strict=True):
            tree = capture.WORK / pin[0]
            cli = tree / "target/release/cairo-compile"
            data["names"][k] = {}
            for name, text in data["inputs"].items():
                f = t / (name + ".cairo")
                f.write_text(text)
                out = t / "names.sierra"
                subprocess.run(
                    [cli, "-sr", f, out],
                    cwd=tree,
                    env=capture.ENV,
                    timeout=90,
                    check=True,
                )
                data["names"][k][name] = out.read_text()
            require(
                capture.digest(cli) == data["revisions"][k]["frontend"],
                "frontend drift",
            )
    data["bindings"] = [collect.sample(k, data["names"][k]) for k in "AB"]
    verify(data)
    return data


def read():
    data = json.loads(gzip.decompress(OUTPUT.read_bytes()))
    verify(data)
    return data


def image(d, key, arm):
    return dict(d["programs"][arm][key], named=d["names"][arm][key])


if __name__ == "__main__":
    d = build()
    if OUTPUT.exists():
        previous = read()
        for k in d.keys() - {"machine"}:
            require(d[k] == previous[k], "drift " + k)
    else:
        with OUTPUT.open("xb") as fp:
            fp.write(
                gzip.compress(
                    json.dumps(d, sort_keys=True, separators=(",", ":")).encode(),
                    mtime=0,
                )
            )
