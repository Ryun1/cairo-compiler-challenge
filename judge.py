"""Trusted probes. Every metric is lower-is-better and retains its own unit."""
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from downstream import CONFIG, ROOT, WORK, output

INPUTS = ROOT / "workloads"
PROGRAMS = {
    "division": ("division.cairo", {"boundaries", "residue_chain"}),
    "hash": ("hash.cairo", {"blake_chain"}),
    "consumer": ("consumer/src/lib.cairo", {"truncated_transfer", "transfer_batch"}),
}
EDITS = {"structural edit (top)", "structural edit (end)", "contract trivia edit", "plain trivia edit"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def identity():
    files = [ROOT / name for name in ("challenge.json", "challenge.py", "judge.py", "downstream.py")]
    for directory in (INPUTS, ROOT / "assurance"):
        files.extend(path for path in directory.rglob("*") if path.is_file())
    return {str(path.relative_to(ROOT)): digest(path) for path in sorted(files)}


def lean_guard():
    report = output(ROOT, "lean", "-DwarningAsError=true", "assurance/Division.lean")
    if report != "'Division.exact_division' depends on axioms: [propext, Classical.choice, Quot.sound]":
        raise ValueError("Unexpected Lean dependencies: " + report)
    return report


def reviewed_division(casm):
    for name in ("gap", "shifted"):
        if casm == (ROOT / "assurance" / (name + ".casm")).read_bytes():
            return name
    raise ValueError("Unreviewed division CASM. Check its semantics and proof before adoption.")


def measure(command, cwd, metrics, prefix, threads=1, **extra):
    env = dict(os.environ, RAYON_NUM_THREADS=str(threads), NO_COLOR="1", **extra)
    with tempfile.TemporaryFile() as log:
        start = time.perf_counter_ns()
        with subprocess.Popen(command, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT) as child:
            _, status, usage = os.wait4(child.pid, 0)
            child.returncode = os.waitstatus_to_exitcode(status)
        elapsed = time.perf_counter_ns() - start
        log.seek(0)
        text = log.read().decode()
    if child.returncode:
        raise RuntimeError(f"{command} exited {child.returncode}\n{text[-3000:]}")
    metrics[prefix + ".wall_ms"] = elapsed / 1e6
    metrics[prefix + ".cpu_ms"] = (usage.ru_utime + usage.ru_stime) * 1000
    metrics[prefix + ".rss_bytes"] = usage.ru_maxrss * (1 if platform.system() == "Darwin" else 1024)
    return text


def execution(text, expected):
    matches = re.findall(
        r'^test .*?::(\w+) \.\.\. ok \(gas usage est\.: (\d+)\)\n'
        r'    steps: (\d+)\n    memory holes: (\d+)(?:\n    builtins: \((.*)\))?', text, re.M)
    if len(matches) != len(expected) or {m[0] for m in matches} != expected:
        raise ValueError("Wrong test set or missing resource data: " + text[:500])
    if f"test result: ok. {len(expected)} passed; 0 failed; 0 ignored; 0 filtered out;" not in text:
        raise ValueError("Incomplete execution")
    metrics = {}
    for name, gas, steps, holes, builtins in matches:
        counters = {"gas": int(gas), "steps": int(steps), "holes": int(holes)}
        if builtins:
            counters.update(json.loads("{" + builtins + "}"))
        metrics.update({f"vm.{name}.{key}": value for key, value in counters.items()})
    return metrics


def compile_probes(binaries, tmp, metrics, artifacts):
    for name, (relative, expected) in PROGRAMS.items():
        source = tmp / (name + ".cairo")
        shutil.copyfile(INPUTS / relative, source)
        text = measure([binaries["cairo-test"], "-s", "--print-resource-usage", source],
                       tmp, metrics, "test." + name)
        metrics.update(execution(text, expected))
        sierra = tmp / (name + ".sierra")
        casm = tmp / (name + ".casm")
        measure([binaries["cairo-compile"], "-s", source, sierra], tmp, metrics, "compile." + name)
        measure([binaries["sierra-compile"], sierra, casm], tmp, metrics, "lower." + name)
        for artifact in (sierra, casm):
            artifacts[artifact.name] = digest(artifact)
            metrics[artifact.name + ".text_bytes"] = artifact.stat().st_size
        if name == "division":
            artifacts["template"] = reviewed_division(casm.read_bytes())


def edit_probes(binary, tmp, metrics):
    text = measure([binary], tmp, metrics, "analysis", CARGO_TARGET_DIR=str(tmp))
    blocks = re.split(r"^== (.*?): (\d+) query executions, .*?\n", text, flags=re.M)
    if len(blocks) != 1 + 3 * len(EDITS) or set(blocks[1::3]) != EDITS:
        raise ValueError("Missing incremental analysis scenarios")
    for label, total, lines in zip(blocks[1::3], blocks[2::3], blocks[3::3]):
        prefix = "edit." + label
        metrics[prefix + ".queries"] = int(total)
        count = re.search(r"^\s*(\d+)  file_content$", lines, re.M)
        if count:
            metrics[prefix + ".file_content"] = int(count[1])


def seed_registry(binary):
    # Only the registry index is shared. Each arm unpacks its own bundled standard library.
    cache = WORK / "registry-seed"
    if not (cache / "ready").exists():
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            shutil.copytree(INPUTS / "consumer", tmp, dirs_exist_ok=True)
            subprocess.run([binary, "fetch"], cwd=tmp, check=True,
                           env=dict(os.environ, SCARB_CACHE=str(cache)))
        (cache / "ready").touch()


def canonical_sierra(path):
    # Only declaration IDs and exact references to them may be alpha-renamed.
    program = json.loads(path.read_bytes())
    ids = {}
    for kind in ("type_declarations", "libfunc_declarations", "funcs"):
        for index, declaration in enumerate(program[kind]):
            item = declaration["id"]
            key = (item["id"], item["debug_name"])
            if key in ids or not key[1]:
                raise ValueError("Ambiguous Sierra identifier")
            ids[key] = f"{kind}:{index}"

    def rename(node):
        if isinstance(node, list):
            return [rename(v) for v in node]
        if isinstance(node, dict):
            if node.keys() == {"id", "debug_name"} and isinstance(node["id"], int):
                key = (node["id"], node["debug_name"])
                if key in ids:
                    return dict(node, id=ids[key])
            return {k: rename(v) for k, v in node.items()}
        return node
    data = json.dumps(rename(program), sort_keys=True).encode()
    return hashlib.sha256(data).hexdigest()


def core_files(root):
    return {str(p.relative_to(root)): digest(p) for p in root.rglob("*.cairo")}


def scarb_probes(binary, tmp, metrics, artifacts, raw, core):
    for threads in CONFIG["threads"]:
        project = tmp / f"consumer-{threads}"
        shutil.copytree(INPUTS / "consumer", project)
        env = {"SCARB_CACHE": str(project / "cache"), "SCARB_TARGET_DIR": str(project / "target")}
        for part in ("configs", "cache"):
            shutil.copytree(WORK / "registry-seed/registry" / part, project / "cache/registry" / part)
        command = [binary, "--offline", "build"]
        for mode in ("fresh", "repeat", "edit", "clean_edit"):
            if mode == "edit":
                shutil.copyfile(INPUTS / "division.cairo", project / "src/division.cairo")
                with (project / "src/lib.cairo").open("a") as lib:
                    lib.write("\npub mod division;\n")
            if mode == "clean_edit":
                env["SCARB_TARGET_DIR"] = str(project / "clean-target")
            measure(command, project, metrics, f"scarb.{threads}t.{mode}", threads, **env)
            if mode == "fresh":
                bundled, = (project / "cache/registry/std").glob("*/core/src")
                if core_files(bundled) != core_files(core):
                    raise ValueError("Scarb embedded a different corelib")
            for ext in ("sierra.json", "casm"):
                path = Path(env["SCARB_TARGET_DIR"]) / "dev" / ("consumer." + ext)
                if not path.stat().st_size:
                    raise ValueError("Empty artifact")
                edited = mode in ("edit", "clean_edit")
                key = ("scarb.edited." if edited else "scarb.") + ext
                raw[f"{threads}t.{mode}.{ext}"] = digest(path)
                value = canonical_sierra(path) if ext == "sierra.json" else digest(path)
                if edited and value == artifacts["scarb." + ext]:
                    raise ValueError("Scarb ignored the new division module")
                if artifacts.setdefault(key, value) != value:
                    raise ValueError("Scarb artifact differs across thread counts or repeat build")
                metrics[f"{key}.{threads}t.bytes"] = path.stat().st_size


def sample(arm, binaries):
    metrics, artifacts, raw = {}, {}, {}
    with tempfile.TemporaryDirectory(dir=WORK) as directory:
        tmp = Path(directory)
        compile_probes(binaries, tmp, metrics, artifacts)
        edit_probes(binaries["ls_reexec"], tmp, metrics)
        if "scarb" in binaries:
            core = binaries["cairo-compile"].parents[2] / "corelib/src"
            scarb_probes(binaries["scarb"], tmp, metrics, artifacts, raw, core)
    return {"arm": arm, "raw_downstream": raw, "metrics": metrics, "artifacts": artifacts}


def compare(rows):
    if "".join(row["arm"] for row in rows) != CONFIG["order"]:
        raise ValueError("Incomplete or reordered comparison")
    for arm in "AB":
        first, second = [row for row in rows if row["arm"] == arm]
        if first["artifacts"] != second["artifacts"]:
            raise ValueError(f"Non-reproducible artifacts in arm {arm}")
    metrics = rows[0]["metrics"]
    if any(row["metrics"].keys() != metrics.keys() for row in rows):
        raise ValueError("Metric set changed, review before comparing")
    summary = {}
    for name in sorted(metrics):
        a, b, c, d = [row["metrics"][name] for row in rows]
        control, candidate = (a + d) / 2, (b + c) / 2
        timing = name.endswith((".wall_ms", ".rss_bytes", ".cpu_ms"))
        if not timing and (a != d or b != c):
            raise ValueError("Non-reproducible counter: " + name)
        floor = max(CONFIG["noise_floor"], abs(a - d) / control if control else 0) if timing else 0
        delta = (candidate / control - 1) if control else None
        if b > a * (1 + floor) and c > d * (1 + floor):
            signal = "regression"
        elif b < a * (1 - floor) and c < d * (1 - floor):
            signal = "improvement"
        else:
            signal = "inconclusive" if timing else "unchanged"
        summary[name] = {"base": control, "candidate": candidate, "delta": delta,
                         "floor": floor, "signal": signal}
    return summary
