"""Execute a corpus on the same VM. Verify raw return transcripts without compiler binaries."""

import gzip
import hashlib
import json
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from host_runner import HERE, capture

# isort: split
from compiled_pair import image
from layouts import Module, ensure, field


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":")).encode()


def digest(x):
    return hashlib.sha256(canonical(x)).hexdigest()


def store(path, payload):
    with path.open("xb") as f:
        f.write(gzip.compress(canonical(payload), mtime=0))


def load(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def responses(iface, budget, line, i):
    seq, ordinal, steps, holes, gas, uses, tag, *words = line.split()
    ensure((int(seq), int(ordinal)) == (i, iface.ordinal), "misrouted call")
    ensure(int(steps) > 0 and int(holes) >= 0, "bad resources")
    metrics = {"steps": int(steps), "holes": int(holes)}
    ensure((gas != "-") == iface.metered, "gas ABI")
    if gas != "-":
        ensure(0 <= int(gas) <= budget, "gas outside budget")
        metrics["gas"] = budget - int(gas)
    ensure(
        re.fullmatch(r"\[([a-zA-Z0-9_]+=\d+(,[a-zA-Z0-9_]+=\d+)*)?\]", uses),
        "bad builtins",
    )
    if uses != "[]":
        for usage in uses[1:-1].split(","):
            builtin, count = usage.split("=")
            ensure(builtin not in metrics, "duplicate token")
            metrics[builtin] = int(count)
    payload = [json.loads(x) for x in words]
    if tag == "panic":
        ensure(iface.tagged, "untagged panic")
        return {tag: [field(x) for x in payload]}, metrics
    ensure(tag == "ok", "bad outcome")
    return {tag: iface.decode(payload)}, metrics


def batch(data, requests):
    records = {k: [] for k in data["inputs"]}
    identifiers = set()
    for job in requests:
        ident = job["id"]
        ensure(
            isinstance(ident, str) and ident and ident not in identifiers,
            "invalid case id",
        )
        identifiers.add(ident)
        ensure(
            set(job) <= {"id", "module", "method", "gas", "args", "expect"},
            "unknown request option",
        )
        records[job["module"]].append(job)
    ensure(all(records.values()), "module without tests")
    for key, jobs in records.items():
        arms = {k: Module(image(data, k, key)) for k in "AB"}
        calls = []
        for job in jobs:
            label = job["method"]
            if "::" not in label:
                label = f"{key}::{key}::{label}"
            a, b = [arms[k].function(label) for k in "AB"]
            ensure(
                (a.inputs, a.result) == (b.inputs, b.result),
                "changed interface " + label,
            )
            gas = job.get("gas", 10**9)
            forms = {
                arm: (sig, sig.request(job["args"], gas))
                for arm, sig in zip("AB", (a, b), strict=True)
            }
            calls.append((job, gas, forms))
        yield key, calls


def scripts():
    return {
        p: capture.digest(HERE / p)
        for p in (
            "runner.rs",
            "layouts.py",
            "compare_user.py",
            "host_runner.py",
            "source_pair.py",
            "../joinordercheck/compiled_pair.py",
        )
    }


def execute(data, requests, exe, info):
    ensure(
        info["base"]
        == {
            k: v
            for k, v in data["revisions"]["A"].items()
            if k not in ("frontend", "backend")
        },
        "wrong VM base",
    )
    ensure(
        capture.digest(exe) == info["executable"]
        and info["source"] == capture.digest(HERE / "runner.rs"),
        "runner drift",
    )
    calls = dict(batch(data, requests))
    result = {
        "images": digest(data),
        "requests": requests,
        "runner": info,
        "request_hash": digest(requests),
        "scripts": scripts(),
        "samples": [],
        "runs": {},
    }
    with tempfile.TemporaryDirectory(dir=capture.WORK) as t:
        sierra = Path(t) / "input.sierra"
        for arm in "ABBA":
            run = {}
            for key, jobs in calls.items():
                src = data["programs"][arm][key]["sierra"]
                sierra.write_text(src)
                lines = "".join(forms[arm][1] + "\n" for _, _, forms in jobs)
                try:
                    run[key] = subprocess.check_output(
                        [exe, sierra],
                        input=lines,
                        text=True,
                        env=capture.ENV,
                        cwd=t,
                        timeout=180,
                    )
                except subprocess.CalledProcessError as exc:
                    raise ValueError(
                        f"VM failed on {key} after {len(exc.stdout.splitlines())} calls"
                    ) from exc
            ensure(result["runs"].setdefault(arm, run) == run, "unstable VM")
            result["samples"].append([arm, digest(run)])
    return result


def verify(data, requests, result):
    ensure(result["scripts"] == scripts(), "model drift")
    ensure(
        result["images"] == digest(data)
        and canonical(result["requests"]) == canonical(requests),
        "corpus binding",
    )
    ensure(result["request_hash"] == digest(requests), "changed vector binding")
    info = result["runner"]
    ensure(
        info["source"] == result["scripts"]["runner.rs"]
        and info["base"]
        == {
            k: v
            for k, v in data["revisions"]["A"].items()
            if k not in ("frontend", "backend")
        },
        "VM source binding",
    )
    runs = result["runs"]
    ensure(
        set(runs) == {"A", "B"}
        and all(set(rows) == set(data["inputs"]) for rows in runs.values()),
        "missing calls",
    )
    ensure(
        result["samples"] == [[k, digest(runs[k])] for k in "ABBA"], "transcript drift"
    )
    for key, calls in batch(data, requests):
        arms = {arm: runs[arm][key].splitlines() for arm in "AB"}
        ensure(
            all(len(lines) == len(calls) for lines in arms.values()), "wrong call count"
        )
        for i, (job, gas, forms) in enumerate(calls):
            (x, a), (y, b) = [responses(forms[k][0], gas, arms[k][i], i) for k in "AB"]
            ensure(x == y, "differential mismatch " + job["id"] + " " + repr((x, y)))
            if "expect" in job:
                ensure(
                    canonical(job["expect"]) == canonical(x),
                    "oracle mismatch " + job["id"] + " " + repr(x),
                )
            yield job, x, a, b


def summarize(rows):
    totals = {}
    for job, outcome, a, b in rows:
        label = job["module"] + "." + job["method"] + "." + next(iter(outcome))
        stats = totals.setdefault(label, Counter())
        stats["cases"] += 1
        stats["oracle"] += int("expect" in job)
        for metric in sorted(set(a) | set(b)):
            old, new = a.get(metric, 0), b.get(metric, 0)
            stats[metric + "_A"] += old
            stats[metric + "_B"] += new
            stats[metric + "_regressions"] += int(new > old)
        stats["shorter"] += int(a["steps"] > b["steps"])
    return totals
