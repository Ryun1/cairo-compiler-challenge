"""Measure eligibility changes relative to c4c01eb97 at matching policies."""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "batching"))
sys.path.insert(0, str(HERE.parents[1] / "flow"))
from measure import ENV, WORK, diff, digest, host, parse, revision
from sample import source

TREES = {"A": WORK / "batching", "B": WORK / "cursor"}
DRIVERS = {"A": WORK / "batchrun/driver", "B": WORK / "cursorrun/driver"}


def mixed():
    parts = [
        """#[feature("byte-span")]
use core::byte_array::ToByteSpanTrait;

#[inline(never)]
fn adjacent(input: @ByteArray, rates: Span<u32>) -> u64 {
    let mut sum = 0_u64;
    for byte in input.span() {
        sum += byte.into();
        sum += rates.len().into();
    };
    sum
}
"""
    ]
    for n in (0, 1, 3, 4, 5, 30, 31, 32, 63, 96, 127, 512):
        text = "".join(chr(65 + i % 26) for i in range(n))
        expected = sum(text.encode()) + 3 * n
        parts.append(f'''#[test]
fn adjacent_{n}() {{
    let rates=array![1,2,3];
    assert!(adjacent(@"{text}", rates.span()) == {expected});
}}
''')
    return "\n".join(parts)


def programs():
    return {"mixed": mixed(), "broad": source()}


def pins():
    return {
        arm: {**revision(tree), "driver": digest(DRIVERS[arm])}
        for arm, tree in TREES.items()
    }


def test(arm, level, paths):
    vm = {}
    sizes = {}
    for key, file in paths.items():
        proc = subprocess.run(
            [DRIVERS[arm], level, file],
            cwd=TREES[arm],
            text=True,
            env=ENV,
            capture_output=True,
            timeout=120,
            check=False,
        )
        if proc.returncode:
            raise ValueError(proc.stdout[-800:] + proc.stderr[-800:])
        sizes[key] = int(proc.stdout.splitlines()[0].split()[1])
        vm.update(parse(proc.stdout, file.read_text().count("#[test]")))
    return {"vm": vm, "sizes": sizes}


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def report(data):
    for k, group in data["programs"].items():
        a, b = group["A"], group["B"]
        changed = list(diff(a["vm"], b["vm"]))
        print(k, a["sizes"], b["sizes"], "changed", len({name for name, *_ in changed}))
        if k == "1" and a != b:
            raise ValueError("default behavior changed")
        for name, row in b["vm"].items():
            if "adjacent_" in name and row != data["programs"]["1"]["A"]["vm"][name]:
                raise ValueError("non-span loop still changed")
        for name, metric, x, y in changed:
            if "adjacent_" not in name or name.endswith(("_96", "_512")):
                print(name, metric, x, y)


def run():
    data = {"revisions": pins(), "machine": host(), "programs": {}, "samples": []}
    with tempfile.TemporaryDirectory(dir=WORK / "cursorrun") as tmp:
        paths = {}
        for key, src in programs().items():
            paths[key] = Path(tmp) / (key + ".cairo")
            paths[key].write_text(src)
        data["inputs"] = {key: digest(p) for key, p in paths.items()}
        data["inputs"]["driver"] = digest(HERE.parents[1] / "batching/execute.rs")
        for level in "124":
            group = data["programs"].setdefault(level, {})
            for arm in "ABBA":
                result = test(arm, level, paths)
                if group.setdefault(arm, result) != result:
                    raise ValueError("unstable sample")
                row = {"arm": arm, "level": level, "sha256": fingerprint(result)}
                data["samples"].append(row)
                print(level, arm, row["sha256"], flush=True)
    if pins() != data["revisions"]:
        raise ValueError("changed release")
    report(data)
    return data


if __name__ == "__main__":
    dest = Path(sys.argv[1])
    if dest.exists():
        raise ValueError("fresh output required")
    result = run()
    with dest.open("x") as f:
        json.dump(result, f, sort_keys=True, indent=0, separators=(",", ":"))
        f.write("\n")
