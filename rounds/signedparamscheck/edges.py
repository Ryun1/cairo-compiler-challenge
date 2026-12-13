"""Extra half-width and single wide parameter call sites."""

import hashlib
import json
import tempfile
from pathlib import Path

from entries import HERE, PINS, TEMP, TREES, capture, images, mappings

SNAP = HERE / "edges.json"


def sources():
    out = {}
    for width in (32, 64, 128):
        text = images.sources()[f"nested_{width}"]
        ty = f"i{width // 2}"
        narrow = text.replace(f":i{width // 4},", f":{ty},").replace(
            f":i{width // 4})", f":{ty})"
        )
        out[f"half_{width}"] = narrow
        out[f"single_{width}"] = narrow.replace(
            f"apply(a:{ty}", f"apply(a:i{width}"
        ).replace("a.into(),", "a,")
    return out


def sample(arm, group):
    return [arm, hashlib.sha256(json.dumps(group, sort_keys=True).encode()).hexdigest()]


def build():
    trees = {a: capture.WORK / t for a, t in TREES.items()}

    def revisions():
        return {
            a: dict(
                **capture.revision(t),
                frontend=capture.digest(t / "target/release/cairo-compile"),
                backend=capture.digest(t / "target/release/sierra-compile"),
            )
            for a, t in trees.items()
        }

    TEMP.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        root = Path(tmp)
        d = {
            "machine": capture.host(),
            "programs": {},
            "samples": [],
            "inputs": sources(),
            "revisions": revisions(),
            "deps": {k: capture.link(v, root / k) for k, v in trees.items()},
        }
        for arm in "ABBA":
            t = trees[arm]
            if d["revisions"][arm]["commit"] != PINS[t.name]:
                raise ValueError("unrecognized checkout")
            result = {
                n: capture.compile_one(t, root / arm, root, n, s)
                for n, s in sources().items()
            }
            if d["programs"].setdefault(arm, result) != result:
                raise ValueError("unstable compiler")
            row = sample(arm, result)
            d["samples"].append(row)
            print(*row, flush=True)
        if revisions() != d["revisions"]:
            raise ValueError("compiler drift")
    d["functions"] = mappings(d)["functions"]
    return d


def verify(d):
    if d["inputs"] != sources() or set(d["programs"]) != set(TREES):
        raise ValueError("wrong edge inputs")
    for arm, tree in TREES.items():
        if (
            d["revisions"][arm]["commit"] != PINS[tree]
            or d["programs"][arm].keys() != sources().keys()
        ):
            raise ValueError("wrong revision or coverage")
    if d["samples"] != [sample(a, d["programs"][a]) for a in "ABBA"]:
        raise ValueError("receipt drift")


if __name__ == "__main__":
    d = build()
    verify(d)
    with SNAP.open("x") as fp:
        json.dump(d, fp, sort_keys=True, indent=0, separators=(",", ":"))
        fp.write("\n")
