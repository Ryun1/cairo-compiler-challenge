"""Capture the Pool class with the same typed export as Staking."""

import gzip
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(1, str(ROOT / "releaseproof"))
import snapshot as base

TARGET = HERE / "pool.json.gz"
PARAMS = ("staking", "staking::pool::pool::Pool", "get_pool_member_info_v1")


def capture():
    sys.path.insert(1, str(ROOT / "regions" / "linerates"))
    import windows
    from link_driver import cycle, link, staking_setup

    tree = cycle.WORK / "equinox"
    identity = base.read()

    def pins():
        base.require(cycle.revision(tree) == identity["revision"], "wrong build")
        base.require(
            cycle.digest(tree / "target/release/cairo-test")
            == identity["tools"]["cairo-test"],
            "binary drift",
        )
        base.require(
            json.loads(base.bytes_of(staking_setup.verify()))
            == identity["dependencies"],
            "changed inputs",
        )

    pins()
    text = windows.driver(*PARAMS)
    marker = "    // Keep the entire class"
    output = '"functions":functions,'
    base.require(text.count(marker) == text.count(output) == 1, "driver mismatch")
    text = text.replace(
        marker, (ROOT / "releaseproof" / "driver.inc").read_text() + marker
    )
    text = text.replace(output, '"signatures":signatures,"layouts":layouts,' + output)
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as tmp:
        src = Path(tmp) / "pool.rs"
        src.write_text(text)
        driver = Path(tmp) / "pool"
        libs = link(
            tree, driver, driver=src, extra=("cairo_lang_casm", "cairo_lang_runner")
        )
        base.require(libs == identity["results"]["staking"]["libs"], "library drift")
        executable = cycle.digest(driver)

        def run():
            return json.loads(
                subprocess.check_output(
                    [driver, staking_setup.ROOT], cwd=tree, env=cycle.ENV, timeout=480
                )
            )

        first = run()
        second = run()
        base.require(
            first == second and cycle.digest(driver) == executable, "unstable export"
        )
    pins()
    return {
        "version": identity["revision"],
        "host": cycle.host(),
        "driver": executable,
        "libs": libs,
        "source": cycle.digest(HERE / "pool.py"),
        "samples": list(map(base.hash_of, (first, second))),
        "result": first,
    }


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    dest = Path(sys.argv[1])
    base.require(not dest.exists(), "use a fresh output path")
    record = capture()
    if TARGET.exists():
        base.require(
            json.loads(gzip.decompress(TARGET.read_bytes()))["result"]
            == record["result"],
            "prior mismatch",
        )
    with dest.open("xb") as out:
        out.write(gzip.compress(base.bytes_of(record), mtime=0))
    print(record["result"]["hash"], record["samples"])
