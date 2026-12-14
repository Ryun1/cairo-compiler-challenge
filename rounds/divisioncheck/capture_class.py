"""Export a whole compiled Staking class and its bounded division reference slots."""

import argparse
import gzip
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REGIONS = HERE.parent / "regions"
WEIGHTED = REGIONS / "weighted"
TARGET = HERE / "class.json.gz"
PIN = "900df2e9a036807b1b7c88a20866b99939d477c0"
CLASS = "staking::staking::staking::Staking"
REVIEW = WEIGHTED / "project.json"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def pack(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def digest(obj):
    return hashlib.sha256(pack(obj)).hexdigest()


def sources():
    return {
        k: hashlib.sha256((HERE.parent / k).read_bytes()).hexdigest()
        for k in (
            "divisioncheck/export.rs",
            "regions/contracts/link.py",
            "flow/staking_setup.py",
            "regions/weighted/project.json",
        )
    }


def qualify(data):
    independent = json.loads(REVIEW.read_text())
    reference = independent["runs"]["B"]["classes"][CLASS]
    require(
        data["pin"] == independent["revisions"]["B"] and data["pin"]["commit"] == PIN,
        "compiler changed",
    )
    require(
        data["deps"] == independent["deps"] and data["sources"] == sources(),
        "changed project",
    )
    artifact = data["result"]
    require(data["samples"] == [digest(artifact)] * 2, "mismatched runs")
    require(
        artifact["name"] == CLASS and artifact["hash"] == reference["hash"],
        "class hash mismatch",
    )
    require(len(artifact["class"]["bytecode"]) == reference["words"], "class length")
    return artifact


def read():
    return qualify(json.loads(gzip.decompress(TARGET.read_bytes())))


def capture():
    sys.path.insert(0, str(REGIONS / "commission"))
    from link_driver import cycle, link, staking_setup

    tree = cycle.WORK / "weighted"

    def pins():
        return {
            "pin": dict(
                **cycle.revision(tree),
                binary=cycle.digest(tree / "target/release/cairo-test"),
                bench=cycle.digest(tree / "tests/benches/common/mod.rs"),
            ),
            "deps": json.loads(pack(staking_setup.verify())),
            "sources": sources(),
        }

    initial = pins()
    require(initial["pin"]["commit"] == PIN, "wrong checkout")
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as tmp:
        driver = Path(tmp) / "export"
        libs = link(
            tree,
            driver,
            driver=HERE / "export.rs",
            extra=("cairo_lang_casm", "cairo_lang_runner"),
        )
        executable = cycle.digest(driver)

        def collect():
            return json.loads(
                subprocess.check_output(
                    [driver, staking_setup.ROOT], cwd=tree, env=cycle.ENV, timeout=480
                )
            )

        first = collect()
        print("first", first["hash"], len(first["rows"]), flush=True)
        second = collect()
        require(
            first == second and executable == cycle.digest(driver), "unstable output"
        )
        require(pins() == initial, "changed inputs")
    record = dict(
        **initial,
        host=cycle.host(),
        libs=libs,
        driver=executable,
        result=first,
        samples=[digest(first), digest(second)],
    )
    qualify(record)
    if TARGET.exists():
        require(read() == first, "changed evidence")
    else:
        with TARGET.open("xb") as sink:
            sink.write(gzip.compress(pack(record), mtime=0))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run with Python assertions enabled")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--capture", action="store_true")
    if cli.parse_args().capture:
        capture()
    data = read()
    print("Staking", data["hash"], len(data["class"]["bytecode"]), "words")
    print("get_stakers", data["selector"], "root", data["entry"])
    print(
        len(data["functions"]),
        "functions",
        len(data["calls"]),
        "calls",
        len(data["rows"]),
        "sites",
    )
