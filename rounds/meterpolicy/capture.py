"""Record or reproduce fixed-input ABBA observations using existing release CLIs."""

import json
import os
import re
import sys
from hashlib import sha256
from pathlib import Path
from subprocess import PIPE, STDOUT, run
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parents[1] / "workspace/elisionrun"
TREES = {"M": "castchain", "N": "castregion", "O": "schemaread"}
PINS = {
    "M": "887a6b9a7754def709d4648ef0759691272f92bf",
    "N": "e7cdd95e74e0a938e307aa14aace31d69890d495",
    "O": "4532157416b1fed9869670589f347c314583d12b",
}
CLASSES = ("ordinary", "threshold", "direct", "multi", "withdraw", "derived")
TESTS = ("ordinary", "threshold", "derived", "read", "observation")
PAIRS = {
    key: ("NO" if key in ("derived", "observation") else "MN")
    for key in dict.fromkeys(CLASSES + TESTS)
}
SOURCES = [
    "corelib/src/gas.cairo",
    "corelib/src/testing.cairo",
    "crates/cairo-lang-starknet-classes/src/allowed_libfuncs_lists/audited.json",
    "crates/cairo-lang-starknet-classes/src/felt252_serde.rs",
    "crates/cairo-lang-starknet-classes/src/felt252_vec_compression.rs",
]
TOOLS = ["cairo-test", "starknet-compile"]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def invoke(tree, args):
    return run(
        args,
        env={**os.environ, "RAYON_NUM_THREADS": "1"},
        check=False,
        cwd=tree,
        text=True,
        stdout=PIPE,
        stderr=STDOUT,
    )


def tested(tree, source):
    r = invoke(
        tree,
        [
            tree / "target/release/cairo-test",
            "-s",
            "--starknet",
            "--print-resource-usage",
            source,
        ],
    )
    tests = {}
    for line in r.stdout.splitlines():
        if m := re.fullmatch(
            r"test .*::(\w+) \.\.\. (ok|fail) \(gas usage est\.: (\d+)\)", line
        ):
            name, result, gas = m.groups()
            assert name not in tests
            tests[name] = {"result": result, "gas": int(gas)}
        elif m := re.fullmatch(r"    (steps|memory holes): (\d+)", line):
            tests[name][m[1]] = int(m[2])
        elif m := re.fullmatch(r"    (builtins|syscalls): \((.*)\)", line):
            tests[name][m[1]] = json.loads("{" + m[2] + "}")
        elif m := re.fullmatch(r"   .*::(\w+) - Panicked with (.*)\.", line):
            tests[m[1]]["panic"] = m[2]
    assert tests and r.returncode == int(
        any(t["result"] == "fail" for t in tests.values())
    ), r.stdout
    return tests


def capture(temp):
    trees = {arm: WORK / name for arm, name in TREES.items()}
    receipts = {
        "fixtures": {p.name: digest(p) for p in sorted(ROOT.glob("*.cairo"))},
        "tools": {},
        "tests": {},
        "allowlist": {},
    }
    pins = {}
    artifacts = {}
    for arm, tree in trees.items():
        assert invoke(tree, ["git", "rev-parse", "HEAD"]).stdout.strip() == PINS[arm]
        assert (
            invoke(
                tree, ["git", "status", "--porcelain", "--untracked-files=no"]
            ).stdout
            == ""
        )
        receipts["tools"][arm] = {
            "revision": PINS[arm],
            "sources": {f: digest(tree / f) for f in SOURCES},
            "binaries": {f: digest(tree / "target/release" / f) for f in TOOLS},
        }
        probes = receipts["allowlist"][arm] = {}
        for getter in ["get_available_gas", "get_unspent_gas"]:
            path = temp / "probe.cairo"
            path.write_text(
                (ROOT / "probe.cairo").read_text().replace("get_available_gas", getter)
            )
            r = invoke(
                tree,
                [
                    tree / "target/release/starknet-compile",
                    "-s",
                    path,
                    temp / "bad.json",
                ],
            )
            assert (
                r.returncode == 1 and f"Libfunc {getter} is not allowed" in r.stdout
            ), r.stdout
            probes[getter] = r.stdout.splitlines()[0]
    for case, pair in PAIRS.items():
        path = ROOT / f"{case}.cairo"
        for index, arm in enumerate(pair + pair[::-1]):
            tree = trees[arm]
            if case in TESTS:
                trial = tested(tree, path)
                first = receipts["tests"].setdefault(case, {}).setdefault(arm, trial)
                assert first == trial, (case, arm, first, trial)
            if case in CLASSES:
                dest = temp / f"{case}-{index}.json"
                r = invoke(
                    tree, [tree / "target/release/starknet-compile", "-s", path, dest]
                )
                assert r.returncode == 0, r.stdout
                name = f"{case}-{arm}.json"
                content = dest.read_bytes()
                assert artifacts.setdefault(name, content) == content
                key = "reference_sha256" if arm == pair[0] else "candidate_sha256"
                pins.setdefault(case, {})[key] = digest(dest)
    return receipts, pins, artifacts


def main(write):
    with TemporaryDirectory() as folder:
        receipts, pins, artifacts = capture(Path(folder))
    files = {"receipts.json": receipts, "reference-pins.json": pins}
    if write:
        (ROOT / "artifacts").mkdir()
        for name, data in artifacts.items():
            with (ROOT / "artifacts" / name).open("xb") as stream:
                stream.write(data)
        for name, data in files.items():
            with (ROOT / name).open("x") as stream:
                json.dump(data, stream, sort_keys=True, indent=2)
                stream.write("\n")
    else:
        for name, data in artifacts.items():
            assert (ROOT / "artifacts" / name).read_bytes() == data
        for name, data in files.items():
            assert json.loads((ROOT / name).read_text()) == data, name
    print("ABBA: 20 fixture runs, 24 classes, 6 getter rejections")


if __name__ == "__main__":
    if not __debug__:
        sys.exit("run without -O")
    if sys.argv[1:] not in ([], ["--record"]):
        sys.exit("usage: capture.py [--record]")
    main(bool(sys.argv[1:]))
