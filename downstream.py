"""Build a distinct Scarb with each Cairo source tree and verify Cargo resolution."""
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "workspace"
CONFIG = json.loads((ROOT / "challenge.json").read_text())


def output(directory, *args):
    return subprocess.check_output(args, cwd=directory, text=True).strip()


def build_scarb(cairo):
    env = dict(os.environ, RUSTUP_TOOLCHAIN=CONFIG["scarb_rust"],
               CARGO_PROFILE_RELEASE_LTO="false", CARGO_PROFILE_RELEASE_CODEGEN_UNITS="16")
    for name in ("CAIRO_ARCHIVE", "DOCS_RS", "CARGO_TARGET_DIR"):
        env.pop(name, None)
    source = WORK / "scarb"
    pin = CONFIG["scarb_commit"]
    if not source.exists():
        subprocess.run(["git", "clone", "--depth", "1", "--branch", CONFIG["scarb_tag"],
                        CONFIG["scarb"], source], check=True)
    if output(source, "git", "rev-parse", "HEAD") != pin:
        raise ValueError("Wrong Scarb source revision")
    tree = output(cairo, "git", "rev-parse", "HEAD^{tree}")
    directory = WORK / ("scarb-" + tree)
    if not directory.exists():
        subprocess.run(["git", "clone", "--quiet", "--no-checkout", source, directory], check=True)
    subprocess.run(["git", "checkout", "--quiet", "--detach", pin], cwd=directory, check=True)
    if output(directory, "git", "status", "--porcelain", "--", ".", ":(exclude)Cargo.toml",
              ":(exclude)Cargo.lock"):
        raise ValueError("Unexpected edits in Scarb checkout")
    template = output(directory, "git", "show", "HEAD:Cargo.toml")
    lock = output(directory, "git", "show", "HEAD:Cargo.lock")
    names = sorted(set(re.findall(r'^name = "(cairo-lang-[\w-]+)"', lock, re.M)))
    local = {name: cairo / "crates" / name for name in names
             if (cairo / "crates" / name / "Cargo.toml").is_file()}
    if template.rsplit("[", 1)[-1].splitlines()[0] != "patch.crates-io]":
        raise ValueError("Review the pinned Scarb patch table")
    patches = [f'{k} = {{ path = {json.dumps(str(v))} }}' for k, v in local.items()]
    manifest = template + "\n" + "\n".join(patches) + "\n"
    if (directory / "Cargo.toml").read_text() != manifest:
        (directory / "Cargo.toml").write_text(manifest)
    if (directory / "Cargo.lock").read_text().strip() == lock:
        subprocess.run(["git", "apply", ROOT / "assurance/scarb-lock.patch"],
                       cwd=directory, check=True)
    lock_hash = hashlib.sha256((directory / "Cargo.lock").read_bytes()).hexdigest()
    if lock_hash != CONFIG["scarb_lock_sha256"]:
        raise ValueError("Resolved Scarb lock changed: " + lock_hash)
    metadata = json.loads(subprocess.check_output(
        ["cargo", "metadata", "--locked", "--format-version", "1"], cwd=directory, env=env))
    resolved = {}
    for pkg in metadata["packages"]:
        name = pkg["name"]
        if name in local:
            if Path(pkg["manifest_path"]).parent.resolve() != local[name].resolve():
                raise ValueError(f"Wrong source for {name}")
            resolved[name] = pkg["version"]
    if "cairo-lang-compiler" not in resolved:
        raise ValueError("Missing local compiler")
    subprocess.run(["cargo", "build", "--locked", "--release", "-p", "scarb", "--bin", "scarb"],
                   cwd=directory, env=env, check=True)
    return directory / "target/release/scarb", resolved
