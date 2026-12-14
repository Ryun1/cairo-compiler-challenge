"""Rebuild staged bytecode checks and the backend rollback controls."""
from pathlib import Path
import json
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import certificate
from run import HERE, ENV, ROOT, deployed, digest, pins


def capabilities(tree, folder, names, policies):
    exe = folder / "selected"
    with patch.object(deployed, "DRIVER", HERE / "target.rs"):
        libs = deployed.link(tree, exe)
    output = {}
    for policy in policies:
        output[policy] = {}
        for name in names:
            src = HERE / f"{name}.cairo"
            code = subprocess.check_output([exe, policy, src], cwd=tree, env=ENV, timeout=120)
            path = folder / f"{name}-{policy}.sierra"
            path.write_bytes(code)
            output[policy][name] = digest(path)
    return dict(libraries=libs, outputs=output)


def static(tree, folder, name):
    src = HERE / f"{name}.cairo"
    root = tree / "target/release"
    raw, named, casm = [folder / f"{name}.{ext}" for ext in ("raw", "sierra", "casm")]
    for cmd in ([root/"cairo-compile", "-s", src, raw],
                [root/"cairo-compile", "-s", "-r", src, named],
                [root/"sierra-compile", raw, casm]):
        subprocess.run(cmd, cwd=tree, env=dict(ENV, PRINT_CASM_BYTECODE_OFFSETS="1"),
                       check=True, timeout=120)
    end = re.fullmatch(r"ret; // (\d+)", casm.read_text().splitlines()[-1])
    assert end
    body = named.read_text()
    names = re.findall(rf"^{name}::{name}::(\w+)@F(\d+)\(", body, re.M)
    functions = re.split(r"^F\d+:$", body, flags=re.M)[1:]
    pattern = (r"^(array_slice|array_len|u32_try_from_felt252|u32_overflowing_sub|u32_eq|"
               r"array_snapshot_pop_front|felt252_sub|felt252_is_zero|u32_to_felt252|function_call)")
    return dict(source=digest(src), sierra=digest(named), raw=digest(raw), casm=digest(casm),
                words=int(end[1])+1, ops={fn: re.findall(pattern, functions[int(i)], re.M)
                                         for fn, i in names})


def collect(tree, arm, prior=None):
    with TemporaryDirectory(dir=ROOT) as tmp:
        folder = Path(tmp)
        rev = pins({arm:tree})[arm]
        projection = certificate.collect(tree, folder / "extract")
        if prior is not None:
            projection["proof"] = prior["projection"]["proof"]
        projection["proof"] = certificate.check(projection)
        names = ["sample", "frame", "trial", "chunks"]
        metrics = {name:static(tree, folder, name) for name in names}
        policies = ["full", "array_snapshot_pop_front"]
        if arm in "CD":
            policies.append("u32_eq")
        if arm == "D":
            policies.extend(["u32_to_felt252", "felt252_sub", "felt252_is_zero"])
        caps = capabilities(tree, folder, ["sample", "frame"], policies)
        result = dict(revision=rev, projection=projection, metrics=metrics, caps=caps)
        if arm == "D":
            frame = certificate.collect(tree, folder / "exact", "frame")
            frame["proof"] = certificate.check(frame, frame=True)
            result["frame"] = frame
        assert rev == pins({arm:tree})[arm]
        return result


if __name__ == "__main__":
    assert __debug__
    arm, tree = sys.argv[1:]
    result = collect(ROOT/tree, arm)
    print({k:v["words"] for k,v in result["metrics"].items()})
    with (HERE / f"emitted-{arm}.json").open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
