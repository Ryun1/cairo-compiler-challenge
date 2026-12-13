#!/usr/bin/env python3
"""Local review driver for trusted Cairo revisions."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile

from downstream import CONFIG, ROOT, WORK, build_scarb, output
from judge import PROGRAMS, compare, digest, identity, lean_guard, sample, seed_registry

BASE = CONFIG["base"]
TOOLS = ("cairo-compile", "sierra-compile", "cairo-test")


def git(directory, *args):
    return output(directory, "git", *args)


def setup(source, revision):
    for name, rev in (("base", BASE), ("candidate", revision)):
        directory = WORK / name
        if not directory.exists():
            subprocess.run(["git", "clone", "--no-checkout", source, directory], check=True)
            subprocess.run(["git", "checkout", "--detach", rev], cwd=directory, check=True)
        if git(directory, "rev-parse", "HEAD") != rev:
            raise ValueError(f"{directory} already exists at another revision. Use a separate checkout.")
        print(name, rev)


def revision(directory):
    if git(directory, "status", "--porcelain"):
        raise ValueError(f"Dirty tree: {directory}. Commit the change or replay its staged patch.")
    subprocess.run(["git", "merge-base", "--is-ancestor", BASE, "HEAD"], cwd=directory, check=True)
    if git(directory, "diff", "--name-only", BASE, "HEAD", "--", "tests/benches"):
        raise ValueError("Benchmark sources must match the baseline")
    return {"commit": git(directory, "rev-parse", "HEAD"),
            "tree": git(directory, "rev-parse", "HEAD^{tree}"),
            "cargo_lock": digest(directory / "Cargo.lock")}


def build(directory, downstream):
    record = revision(directory)
    args = ["cargo", "build", "--locked", "--release", "--message-format=json-render-diagnostics"]
    for name in TOOLS:
        args.extend(["-p", name, "--bin", name])
    args.extend(["-p", "tests", "--bench", "ls_reexec"])
    lines = output(directory, *args)
    tools = {}
    for line in lines.splitlines():
        msg = json.loads(line)
        if msg.get("executable") and msg["target"]["name"] in (*TOOLS, "ls_reexec"):
            tools[msg["target"]["name"]] = Path(msg["executable"])
    if set(tools) != {*TOOLS, "ls_reexec"}:
        raise ValueError("Missing release executable")
    if downstream:
        tools["scarb"], record["scarb_crates"] = build_scarb(directory)
        record["scarb_version"] = output(directory, tools["scarb"], "--version")
    record["executables"] = {name: digest(path) for name, path in tools.items()}
    return tools, record


def host():
    cpu = platform.processor()
    if platform.system() == "Darwin":
        cpu = output(ROOT, "sysctl", "-n", "machdep.cpu.brand_string")
    elif Path("/proc/cpuinfo").exists():
        cpu = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                    if line.startswith("model name")), cpu)
    return {"platform": platform.platform(), "cpu": cpu, "logical_cores": os.cpu_count(),
            "rust": output(ROOT, "rustc", "--version"), "cargo": output(ROOT, "cargo", "--version"),
            "python": platform.python_version(), "lean": output(ROOT, "lean", "--version")}


def bench(args):
    if args.out.exists():
        raise ValueError("Choose a fresh receipt path")
    pins = identity()
    proof = lean_guard()
    sources = {"A": WORK / "base", "B": args.candidate.resolve()}
    if git(sources["A"], "rev-parse", "HEAD") != BASE:
        raise ValueError("Control does not match challenge.json")
    tools, revisions = {}, {}
    for arm, directory in sources.items():
        if arm == "B" and directory == sources["A"]:
            tools[arm], revisions[arm] = tools["A"], revisions["A"]
        else:
            tools[arm], revisions[arm] = build(directory, not args.core_only)
    if not args.core_only:
        seed_registry(tools["A"]["scarb"])
    rows = []
    for arm in CONFIG["order"]:
        print("Measuring", arm, flush=True)
        rows.append(sample(arm, tools[arm]))
    if identity() != pins:
        raise ValueError("Challenge inputs changed during measurement")
    for arm, directory in sources.items():
        if revision(directory)["tree"] != revisions[arm]["tree"]:
            raise ValueError("Compiler sources changed during measurement")
    summary = compare(rows)
    drift = [name for name, value in rows[0]["artifacts"].items()
             if rows[1]["artifacts"][name] != value]
    receipt = {"schema": 1, "utc": datetime.now(timezone.utc).isoformat(),
               "scope": "core" if args.core_only else "core+scarb", "machine": host(),
               "judge": pins, "revisions": revisions, "lean": proof,
               "samples": rows, "metrics": summary, "changed_artifacts": drift,
               "review": "screening only, independent review required"}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as dest:
        json.dump(receipt, dest, indent=2, sort_keys=True)
        dest.write("\n")
    report(receipt)


def verify(receipt):
    if receipt["revisions"]["A"]["commit"] != BASE or receipt["lean"] != lean_guard():
        raise ValueError("Wrong control revision or Lean result")
    drift = [key for key, value in receipt["samples"][0]["artifacts"].items()
             if receipt["samples"][1]["artifacts"][key] != value]
    if sorted(drift) != sorted(receipt["changed_artifacts"]):
        raise ValueError("Incorrect artifact drift")
    summary = compare(receipt["samples"])
    if summary != receipt["metrics"] or receipt["judge"] != identity():
        raise ValueError("Receipt summary or challenge identity differs")
    return summary


def report(receipt):
    summary = verify(receipt)
    print(receipt["scope"], receipt["machine"]["cpu"], receipt["review"])
    print("Changed artifacts:", ", ".join(receipt["changed_artifacts"]) or "none")
    for name, metric in summary.items():
        if metric["signal"] in ("improvement", "regression"):
            print(f'{metric["signal"]:12s} {name:43s} {metric["base"]:12.2f} → {metric["candidate"]:.2f}')


def qualify(paths):
    receipts = [json.loads(p.read_text()) for p in paths]
    control, first, second = receipts
    for receipt in receipts:
        verify(receipt)
        for field in ("machine", "scope", "judge"):
            if receipt[field] != control[field]:
                raise ValueError("Comparison mismatch: " + field)
        if receipt["revisions"]["A"] != control["revisions"]["A"]:
            raise ValueError("Different baseline build")
    if len({r["utc"] for r in receipts}) != 3:
        raise ValueError("Supply independent receipts")
    if control["revisions"]["A"] != control["revisions"]["B"]:
        raise ValueError("First receipt must be a same-build control")
    if first["revisions"] != second["revisions"]:
        raise ValueError("Different candidate builds")
    if first["scope"] != "core+scarb":
        raise ValueError("Downstream coverage required")
    signals = {"improvement": [], "regression": [], "investigate": []}
    for key, noise in control["metrics"].items():
        floor = max(noise["floor"], abs(noise["delta"] or 0))
        outcomes = []
        for run in (first, second):
            metric = run["metrics"][key]
            if metric["signal"] in signals and (metric["delta"] is None or abs(metric["delta"]) > floor):
                outcomes.append(metric["signal"])
        if len(outcomes) == 2 and outcomes[0] == outcomes[1]:
            signals[outcomes[0]].append(key)
        elif outcomes:
            signals["investigate"].append(key)
    print(json.dumps(signals, indent=2))
    if signals["regression"] or not signals["improvement"]:
        raise SystemExit("Hold for review. No automatic promotion.")


def capture(directory, path, compiler_only):
    # Use the index so unstaged experiments cannot enter the patch.
    paths = [".", ":(exclude)research"] if compiler_only else ["."]
    patch = subprocess.check_output(
        ["git", "diff", "--cached", "--binary", "--full-index", BASE, "--", *paths], cwd=directory)
    if not patch:
        raise ValueError("No staged difference from the pin")
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        subprocess.run(["git", "read-tree", BASE], cwd=directory, env=env, check=True)
        subprocess.run(["git", "apply", "--cached", "--whitespace=error", "-"],
                       cwd=directory, env=env, check=True, input=patch)
        tree = subprocess.check_output(["git", "write-tree"], cwd=directory, env=env, text=True).strip()
    subprocess.run(["git", "diff", "--cached", "--exit-code", tree, "--", *paths],
                   cwd=directory, check=True)
    with path.open("xb") as dest:
        dest.write(patch)
    print("Replayed tree", tree, "patch SHA-256", hashlib.sha256(patch).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(required=True, dest="command")
    init = cmds.add_parser("setup")
    init.add_argument("--source", default=CONFIG["cairo"])
    init.add_argument("--revision", default=BASE, help="full candidate commit")
    cmds.add_parser("cases")
    cmds.add_parser("guard")
    run = cmds.add_parser("bench")
    run.add_argument("--core-only", action="store_true")
    run.add_argument("--out", required=True, type=Path)
    submit = cmds.add_parser("capture")
    submit.add_argument("--out", type=Path, default=ROOT / "submission.patch")
    submit.add_argument("--compiler-only", action="store_true", help="omit fork research/ notes")
    for cmd in (run, submit):
        cmd.add_argument("--candidate", type=Path, default=WORK / "candidate")
    cmds.add_parser("qualify").add_argument("receipts", nargs=3, type=Path)
    cmds.add_parser("report").add_argument("receipt", type=Path)
    args = parser.parse_args()
    for key in ("CARGO_TARGET_DIR", "CARGO_MANIFEST_DIR", "SCARB_TARGET_DIR", "SCARB_CACHE"):
        os.environ.pop(key, None)
    if args.command == "setup":
        setup(args.source, args.revision)
    elif args.command == "cases":
        for name, (_, tests) in PROGRAMS.items():
            print(name, ", ".join(sorted(tests)))
        print("Salsa diagnostic re-execution, Scarb fresh/repeat builds at", CONFIG["threads"], "threads")
    elif args.command == "guard":
        print(lean_guard())
    elif args.command == "bench":
        bench(args)
    elif args.command == "qualify":
        qualify(args.receipts)
    elif args.command == "capture":
        capture(args.candidate.resolve(), args.out, args.compiler_only)
    elif args.command == "report":
        report(json.loads(args.receipt.read_text()))


if __name__ == "__main__":
    main()
