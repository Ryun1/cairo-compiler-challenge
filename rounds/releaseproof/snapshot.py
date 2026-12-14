"""Capture the integrated compiler's public arithmetic artifacts."""

import gzip
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PIN = "c8dca1b63e233152403504109340fd9989e9f4c2"
ARTIFACT = HERE / "integrated.json.gz"
BILLING = ROOT / "regions" / "linerates" / "billing"
CONTRACTS = {
    "staking": ("staking::staking::staking::Staking", "get_stakers"),
    "billing": ("billing::billing", "settle"),
}
FILES = (
    "releaseproof/snapshot.py",
    "releaseproof/driver.inc",
    "divisioncheck/export.rs",
    "flow/measure.py",
    "flow/staking_setup.py",
    "regions/commission/link_driver.py",
    "regions/contracts/link.py",
    "regions/linerates/windows.py",
    "regions/linerates/billing/cairo_project.toml",
    "regions/linerates/billing/lib.cairo",
    "balanceplan/fixtures.py",
    "balanceproof/inputs.py",
    "translation/assemble.rs",
    "translation/capture.py",
)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def bytes_of(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def hash_of(value):
    return hashlib.sha256(bytes_of(value)).hexdigest()


def files():
    return {
        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in FILES
    }


def check(data):
    require(data["files"] == files(), "source digest mismatch")
    require(data["revision"]["commit"] == PIN, "wrong compiler")
    require(set(data["results"]) == set(CONTRACTS) | {"balances"}, "scope")
    for key, record in data["results"].items():
        require(record["outputs"] == [hash_of(record["data"])] * 2, "unstable output")
        if key in CONTRACTS:
            require(record["data"]["name"] == CONTRACTS[key][0], "wrong contract")
    return data


def read(path=ARTIFACT):
    return check(json.loads(gzip.decompress(path.read_bytes())))


def capture():
    sys.path[:0] = [str(ROOT / subdir) for subdir in ("balanceproof", "translation")]
    import capture as compiler
    import inputs

    sys.path.insert(0, str(ROOT / "regions" / "linerates"))
    import windows
    from link_driver import link, staking_setup

    tree = compiler.WORK / "equinox"
    tools = tree / "target/release"

    def metadata():
        return {
            "revision": compiler.revision(tree),
            "tools": {
                p: compiler.digest(tools / p)
                for p in ("cairo-compile", "sierra-compile", "cairo-test")
            },
            "bench": compiler.digest(tree / "tests/benches/common/mod.rs"),
            "dependencies": json.loads(bytes_of(staking_setup.verify())),
            "files": files(),
        }

    meta = metadata()
    require(meta["revision"]["commit"] == PIN, "unexpected compiler")

    def record(libs, driver, fn):
        rows = {}
        hashes = []
        for i in range(2):
            sample = fn()
            if i:
                require(rows == sample, "unstable compiler")
            else:
                rows = sample
            hashes.append(hash_of(sample))
            print(i, hashes[-1], flush=True)
        return {
            "libs": libs,
            "driver": compiler.digest(driver),
            "outputs": hashes,
            "data": rows,
        }

    results = {}
    with tempfile.TemporaryDirectory(dir=compiler.WORK) as tmp:
        cache = Path(tmp)
        for key, (contract, entry) in CONTRACTS.items():
            project = staking_setup.ROOT if key == "staking" else BILLING
            text = windows.driver(key, contract, entry)
            marker = "    // Keep the entire class"
            output = '"functions":functions,'
            require(text.count(marker) == text.count(output) == 1, "driver layout")
            text = text.replace(marker, (HERE / "driver.inc").read_text() + marker)
            text = text.replace(
                output, '"signatures":signatures,"layouts":layouts,' + output
            )
            source = cache / (key + ".rs")
            source.write_text(text)
            driver = cache / key
            libs = link(
                tree,
                driver,
                driver=source,
                extra=("cairo_lang_casm", "cairo_lang_runner"),
            )

            def build(driver=driver, project=project):
                return json.loads(
                    subprocess.check_output(
                        [driver, project], cwd=tree, env=compiler.ENV, timeout=480
                    )
                )

            print(key, flush=True)
            results[key] = record(libs, driver, build)
        driver = cache / "assemble"
        libs = compiler.link(tree, driver)

        def balances():
            return {
                k: compiler.compile_one(tree, driver, cache, k, s)
                for k, s in inputs.sources().items()
            }

        print("balances", flush=True)
        results["balances"] = record(libs, driver, balances)
    require(meta == metadata(), "compiler changed")
    return check(dict(**meta, host=compiler.host(), results=results))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable Python assertions")
    target = Path(sys.argv[1])
    require(not target.exists(), "use a fresh path")
    data = capture()
    if ARTIFACT.exists():
        prior = read()
        for key, record in data["results"].items():
            require(
                prior["results"][key]["data"] == record["data"], "prior mismatch " + key
            )
    compressed = gzip.compress(bytes_of(data), mtime=0)
    with target.open("xb") as out:
        out.write(compressed)
    print("bytes", len(compressed))
