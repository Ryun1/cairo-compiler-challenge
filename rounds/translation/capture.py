"""Capture standalone function bytecodes without modifying either compiler."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "flow"))
from measure import WORK, ENV, digest, revision, host

COMMITS = {
    "indexguards": "674e76b401ae3aafb5fa064624e951f6ff86075e",
    "outputs": "fbf9cda8207660f167c57b81429b8d4ded5a5fe5",
}


def sources():
    """Several widths and constants, parameterized division, commuted masks."""
    cases = {}
    for n in [8, 16, 32, 64, 128]:
        t = "u" + str(n)
        for d in [3, 17, 251]:
            cases[f"fixed_{n}_{d}"] = (
                f"pub fn pair(x: {t}) -> ({t}, {t}) {{ (x / {d}, x % {d}) }}\n")
        cases[f"bits_{n}"] = (
            f"pub fn triple(x: {t}, y: {t}) -> ({t}, {t}, {t}) {{ (x & y, y ^ x, x | y) }}\n")
        if n < 128:
            op = f"core::integer::{t}_safe_divmod(x, y)"
            cases[f"runtime_{n}"] = (
                f"pub fn pair(x: {t}, y: NonZero<{t}>) -> ({t}, {t}) {{\n"
                f"    let (q, _) = {op};\n    let (_, r) = {op};\n    (q, r)\n}}\n")
    return cases


def link(tree, output):
    """Find exact release rlibs by following Cargo's fingerprints, never by mtime."""
    release = tree / "target/release"
    deps, meta = release / "deps", release / ".fingerprint"
    cli = digest(release / "sierra-compile")
    [owner] = [p for p in deps.glob("sierra_compile-*") if not p.suffix and digest(p) == cli]
    pin = meta / owner.name.replace("_", "-") / "bin-sierra-compile.json"
    libs = {}
    for _, name, _, value in json.loads(pin.read_text())["deps"]:
        if name not in ("cairo_lang_sierra", "cairo_lang_sierra_type_size",
                        "cairo_lang_sierra_to_casm"):
            continue
        fp = value.to_bytes(8, "little").hex()
        pattern = name.replace("_", "-") + "-*/lib-" + name
        [artifact] = [p for p in meta.glob(pattern) if p.read_text() == fp]
        suffix = artifact.parent.name.split("-")[-1]
        libs[name] = deps / ("lib" + name + "-" + suffix + ".rlib")
    if len(libs) != 3:
        raise ValueError("missing Sierra dependency")
    cmd = ["rustc", "--edition=2024", "-O", "-C", "overflow-checks=yes",
           "-L", "dependency=" + str(deps)]
    for name, path in sorted(libs.items()):
        cmd.extend(["--extern", name + "=" + str(path)])
    subprocess.run([*cmd, HERE / "assemble.rs", "-o", output], cwd=tree, check=True, env=ENV)
    return {name: digest(path) for name, path in libs.items()}


def compile_one(tree, assembler, root, name, src):
    release = tree / "target/release"
    file = root / (name + ".cairo")
    file.write_text(src)
    sierra, casm = root / "p.sierra", root / "p.casm"
    def run(*args):
        return subprocess.check_output(args, text=True, env=ENV, cwd=tree, timeout=90)
    run(release / "cairo-compile", "-s", file, sierra)
    run(release / "sierra-compile", sierra, casm)
    words, hints, text = run(assembler, sierra).split("\n", 2)
    if text != casm.read_text():
        raise ValueError("CASM sidecar and standalone compiler disagree")
    return dict(words=json.loads(words), hints=hints, casm=text, sierra=sierra.read_text())


def capture(root):
    def pins():
        result = {}
        for name, commit in COMMITS.items():
            tree = WORK / name
            rev = revision(tree)
            if rev["commit"] != commit:
                raise ValueError(f"Unexpected compiler at {tree}")
            result[name] = dict(rev, frontend=digest(tree / "target/release/cairo-compile"),
                                backend=digest(tree / "target/release/sierra-compile"))
        return result
    data = dict(machine=host(), revisions=pins(), dependencies={}, cases=sources(),
                source={file:digest(HERE/file) for file in ("assemble.rs","capture.py")},
                programs={}, samples=[])
    for name in COMMITS:
        data["dependencies"][name] = link(WORK / name, root / name)
    for arm in "ABBA":
        name = "indexguards" if arm == "A" else "outputs"
        result = {}
        for case, source in data["cases"].items():
            result[case] = compile_one(WORK/name, root/name, root, case, source)
        if result != data["programs"].setdefault(name, result):
            raise ValueError("non-deterministic compiler output")
        fingerprint = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
        data["samples"].append(dict(arm=arm, sha256=fingerprint))
        print(name, len(result), fingerprint, flush=True)
    if pins() != data["revisions"]:
        raise ValueError("Compiler changed")
    return data


if __name__ == "__main__":
    output = Path(sys.argv[1])
    if output.exists():
        raise ValueError("Use fresh output path")
    with tempfile.TemporaryDirectory(dir=WORK/"translationrun") as temp:
        data = capture(Path(temp))
    with output.open("x") as stream:
        json.dump(data, stream, sort_keys=True, indent=2)
        stream.write("\n")
