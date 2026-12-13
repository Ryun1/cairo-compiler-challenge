"""Bind the exact retained images to a gas-checked Sierra entry map."""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "signedparams"))
import images
from images import capture

IMAGE_FILE = HERE.parent / "signedparams/images.json"
ENTRY_FILE = HERE / "entries.json"
TEMP = capture.WORK / "signedparamscheckrun"
TREES = {"A": "spectrum", "B": "signedparams"}
PINS = {
    "spectrum": "c06331688d5c1b677c9b4969c330dbb34461ab03",
    "signedparams": "5de351274a90fd34a73004f52cbef796a7dc28b8",
}


def receipts():
    d = json.loads(IMAGE_FILE.read_text())
    if d["inputs"] != images.sources() or d["programs"].keys() != TREES.keys():
        raise ValueError("unexpected inputs")
    for arm, name in TREES.items():
        if (
            d["revisions"][arm]["commit"] != PINS[name]
            or d["programs"][arm].keys() != d["inputs"].keys()
        ):
            raise ValueError("wrong revision or coverage")
    if d["samples"] != [
        [
            a,
            hashlib.sha256(
                json.dumps(d["programs"][a], sort_keys=True).encode()
            ).hexdigest(),
        ]
        for a in "ABBA"
    ]:
        raise ValueError("capture drift")
    return d


def bind():
    return {
        str(file.relative_to(HERE.parent)): capture.digest(file)
        for file in (
            IMAGE_FILE,
            HERE / "assemble.rs",
            HERE.parent / "translation/capture.py",
        )
    }


def mappings(data):
    output = {"inputs": bind(), "functions": {}}
    TEMP.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TEMP) as d:
        root = Path(d)
        sierra = root / "source.sierra"
        for arm, name in TREES.items():
            tree = capture.WORK / name
            if capture.revision(tree)["commit"] != PINS[name]:
                raise ValueError("changed worktree")
            driver = root / arm
            # Use the exact Cargo fingerprint resolver with this local driver.
            old = capture.HERE
            try:
                capture.HERE = HERE
                deps = capture.link(tree, driver)
            finally:
                capture.HERE = old
            if deps != data["deps"][arm]:
                raise ValueError("wrong libraries")
            result = {}
            for key, raw in data["programs"][arm].items():
                sierra.write_text(raw["sierra"])
                out = subprocess.check_output(
                    [driver, sierra], env=capture.ENV, cwd=tree, text=True, timeout=60
                )
                entries, words, hints, casm = out.split("\n", 3)
                if (json.loads(words), hints, casm) != (
                    raw["words"],
                    raw["hints"],
                    raw["casm"],
                ):
                    raise ValueError("assembled image mismatch")
                result[key] = json.loads(entries)
            output["functions"][arm] = result
    return output


if __name__ == "__main__":
    data = mappings(receipts())
    with ENTRY_FILE.open("x") as f:
        json.dump(data, f, indent=1, sort_keys=True)
        f.write("\n")
