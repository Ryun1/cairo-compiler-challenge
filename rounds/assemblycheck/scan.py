"""Reassemble the retained Sierra and compile the corresponding integrated sources."""

import json
import subprocess
import tempfile
from pathlib import Path

from corpus import (
    HERE,
    RECEIPT,
    TEMP,
    classes,
    collect,
    hash_of,
    inventory,
    pack,
    rename,
    require,
)

TARGET = ("certified", "af2058f56c179ff71c60c061ea736c0134499f9f")
capture = collect.capture


def scripts():
    names = (
        "assemblycheck/corpus.py",
        "assemblycheck/scan.py",
        "signedparamscheck/assemble.rs",
        "translation/capture.py",
        "relationcheck/collect.py",
    )
    return {s: capture.digest(HERE.parent / s) for s in names}


def snapshot(tree):
    pin = capture.revision(tree)
    require(pin["commit"] == TARGET[1], "unexpected integration revision")
    return dict(
        pin,
        frontend=capture.digest(tree / "target/release/cairo-compile"),
        backend=capture.digest(tree / "target/release/sierra-compile"),
    )


def assembler(tree, dst):
    where = capture.HERE
    try:
        capture.HERE = HERE.parent / "signedparamscheck"
        return capture.link(tree, dst)
    finally:
        capture.HERE = where


def retained(tree, driver, root, old):
    si, ca = root / "old.sierra", root / "old.casm"
    si.write_text(old["sierra"])
    subprocess.run(
        [tree / "target/release/sierra-compile", si, ca],
        env=capture.ENV,
        cwd=tree,
        check=True,
        timeout=90,
    )
    text = subprocess.check_output(
        [driver, si], text=True, env=capture.ENV, cwd=tree, timeout=90
    )
    entries, words, hints, casm = text.split("\n", 3)
    require(casm == ca.read_text(), "assembler mismatch")
    measured = {
        "sierra": si.read_text(),
        "entries": json.loads(entries),
        "words": json.loads(words),
        "hints": hints,
        "casm": casm,
    }
    require(
        all(old[k] == measured[k] for k in old), "retained image does not reproduce"
    )
    return measured


def encode(refs, prior, candidate):
    for key in refs:
        diff = pack(prior[key], candidate)
        if diff is not None:
            return dict(diff, reference=key)
    return {"program": candidate}


def decode(refs, prior, saved):
    if set(saved) == {"program"}:
        return saved["program"]
    require(
        saved.keys() in ({"reference"}, {"reference", "rename"})
        and saved["reference"] in refs,
        "unknown reference",
    )
    point = prior[saved["reference"]]
    return point if "rename" not in saved else rename(point, saved["rename"])


def verify(d):
    files, cases = inventory()
    require(
        d["references"] == files and d["scripts"] == scripts(), "corpus or recipe drift"
    )
    require(d["build"]["commit"] == TARGET[1], "integration drift")
    require(
        d["entries"].keys() == {k for k, c in cases.items() if "entries" not in c.old},
        "entry coverage",
    )
    by = classes(cases)
    require(d["integrated"].keys() == by.keys(), "candidate coverage")
    old = {
        k: c.old if "entries" in c.old else dict(c.old, entries=d["entries"][k])
        for k, c in cases.items()
    }
    new = {
        group: decode(refs, old, d["integrated"][group]) for group, refs in by.items()
    }
    hashes = {"A": hash_of(old), "B": hash_of(new)}
    require(d["samples"] == [[arm, hashes[arm]] for arm in "ABBA"], "unstable capture")
    return cases, old, new


def build():
    inputs, cases = inventory()
    by = classes(cases)
    tree = capture.WORK / TARGET[0]
    TEMP.mkdir(exist_ok=True)
    data = {
        "build": snapshot(tree),
        "references": inputs,
        "machine": capture.host(),
        "scripts": scripts(),
        "samples": [],
    }
    records = {}
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        path = Path(tmp)
        driver = path / "driver"
        data["libraries"] = assembler(tree, driver)
        for arm in "ABBA":
            require(snapshot(tree) == data["build"], "changed checkout")
            keys = cases if arm == "A" else by
            result = {}
            for i, key in enumerate(keys):
                ref = key if arm == "A" else by[key][0]
                c = cases[ref]
                try:
                    if arm == "A":
                        measured = retained(tree, driver, path, c.old)
                    else:
                        measured = collect.compile_one(
                            tree, driver, path, c.key, c.source
                        )
                except Exception as err:
                    raise ValueError("failed " + arm + " " + ref) from err
                if arm in records:
                    require(
                        measured == records[arm][key], "unstable " + arm + " " + ref
                    )
                result[key] = measured
                if (i + 1) % 50 == 0:
                    print(arm, i + 1, len(keys), flush=True)
            records[arm] = result
            row = [arm, hash_of(result)]
            print(*row, flush=True)
            data["samples"].append(row)
        require(snapshot(tree) == data["build"], "checkout drift")
    data["entries"] = {
        k: records["A"][k]["entries"]
        for k, c in cases.items()
        if "entries" not in c.old
    }
    data["integrated"] = {
        g: encode(refs, records["A"], records["B"][g]) for g, refs in by.items()
    }
    verify(data)
    return data


if __name__ == "__main__":
    receipt = build()
    with RECEIPT.open("x") as out:
        json.dump(receipt, out, sort_keys=True, separators=(",", ":"), indent=0)
        out.write("\n")
