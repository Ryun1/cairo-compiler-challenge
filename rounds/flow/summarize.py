"""Recompute counts from raw trial records. Never select by aggregate alone."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

import campaign
import stress
from measure import HERE, digest, diff


def read(path):
    return json.loads(path.read_text())


def ranges(values):
    chunks = []
    for v in sorted(values):
        if chunks and chunks[-1][1] == v-1:
            chunks[-1][1] = v
        else:
            chunks.append([v,v])
    return [str(a) if a == b else f"{a}-{b}" for a,b in chunks]


def record(stats, changes):
    tests = set()
    for name, metric, old, new in changes:
        if old == new or min(old, new) < 0 or metric.startswith("syscall."):
            raise ValueError("Invalid delta")
        tests.add((name, new > old))
        stats[metric + (".worse" if new > old else ".better")] += 1
        stats[metric + ".saved"] += old - new
    slower = {n for n, regressed in tests if regressed}
    stats["regressed"] += len(slower)
    stats["strict_gains"] += len({n for n, _ in tests} - slower)


def verify_generated(row, seed, source):
    if row["seed"] != seed or row["sha256"] != hashlib.sha256(source(seed).encode()).hexdigest():
        raise ValueError(f"Unexpected generated source or seed {seed}")


def summarize_stress(folder, cumulative=False):
    pairs = ({"meet":"previous", "cse":"meet"} if cumulative else
             {"candidate":"previous", "chains":"candidate", "typed":"candidate"})
    manifest = read(folder/"manifest.json")
    if set(manifest["trees"]) != set(pairs) | {"previous"} or manifest["generator"] != digest(HERE/"stress.py"):
        raise ValueError("Wrong generator or compiler variants")
    path = folder/"samples.jsonl"
    stats = {k:Counter() for k in pairs}
    counts = 0
    with path.open() as stream:
        for seed, line in enumerate(stream):
            row = json.loads(line)
            verify_generated(row, seed, stress.source)
            vm = row["vm"]
            if vm.keys() != manifest["trees"].keys() or len(vm["previous"]) != 12:
                raise ValueError("Incomplete test")
            for name in stats:
                base = pairs[name]
                record(stats[name], diff(vm[base], vm[name]))
            counts += 1
    if cumulative and any(stats["cse"].values()):
        raise ValueError("CSE changed counters")
    if counts != manifest["seeds"]:
        raise ValueError("Incomplete stress run")
    return dict(manifest=manifest, stats=stats, cases=counts*12, sha256=digest(path))


def summarize_campaign(folder):
    state = read(folder/"summary.json")
    manifest = read(folder/"manifest.json")
    if state["status"] not in ("deadline", "limit"):
        raise ValueError("Campaign incomplete")
    for key, name in [("source","campaign.py"), ("driver_source","search.rs"), ("parser","measure.py")]:
        if manifest[key] != digest(HERE/name):
            raise ValueError("Source changed")
    baseline = read(folder/"baseline.json")
    if baseline.keys() != campaign.SUITES.keys():
        raise ValueError("Incomplete baseline")
    for name, (path, expected) in campaign.SUITES.items():
        if len(baseline[name]["vm"]) != expected:
            raise ValueError("Incomplete baseline cases")
        if name != "starknet" and manifest["suites"][name] != digest(path):
            raise ValueError("Changed input")
    scores = {k:Counter() for k in baseline}
    feasible, better, best, failures = [], [], {}, Counter()
    raw = hashlib.sha256()
    trials = sorted(folder.glob("threshold-*.json"))
    if len(trials) != state["tested"]:
        raise ValueError("Trial count mismatch")
    for path in trials:
        threshold = int(path.stem.split("-")[1])
        trial = read(path)
        raw.update(path.name.encode())
        raw.update(bytes.fromhex(digest(path)))
        if trial.keys() != baseline.keys():
            raise ValueError("Missing workload")
        keep, gain = True, False
        for name, row in trial.items():
            if "error" in row:
                scores[name]["failed"] += 1
                errors = re.findall(r"^\s*(\S+) - Panicked", row["output"], re.M)
                failures.update(errors or [name + ".unclassified"])
                keep = False
                continue
            score = campaign.rank(baseline[name], row)
            saved = row["score"]
            if sorted(saved.pop("regressions")) != sorted(map(list,score.pop("regressions"))):
                raise ValueError("Inconsistent regressions")
            if saved != score:
                raise ValueError("Inconsistent trial scores")
            score = campaign.rank(baseline[name], row)
            pref = campaign.preference(score)
            if pref is None:
                keep = False
                scores[name]["regressed"] += 1
            elif any(pref) or score["improved"]:
                gain = True
                scores[name]["improved"] += 1
                if name not in best or pref > best[name]["rank"]:
                    best[name] = dict(threshold=threshold, rank=pref)
            else:
                scores[name]["equal"] += 1
        if keep:
            feasible.append(threshold)
            if gain:
                better.append(threshold)
    if sum(x["failed"] for x in scores.values()) != state["rejected"] or 120 not in feasible or 120 in better:
        raise ValueError("Default or rejection mismatch")
    path = folder/"differential.jsonl"
    counts = 0
    changes = Counter()
    with path.open() as stream:
        for seed, line in enumerate(stream):
            row = json.loads(line)
            verify_generated(row, seed, campaign.generated)
            if len(row["baseline"]) != 8:
                raise ValueError("Missing case")
            seen = set()
            for name, metric, prev, _ in row["changes"]:
                if (name, metric) in seen or row["baseline"][name].get(metric,0) != prev:
                    raise ValueError("Malformed delta")
                seen.add((name, metric))
            record(changes, row["changes"])
            counts += 1
    if state["generated"] != counts:
        raise ValueError("Missing generated seed")
    return dict(manifest=manifest, status=state["status"], updated=state["updated"],
                trials=len(trials), scores=scores, failures=failures, best=best,
                eligible=ranges(feasible), global_improvements=ranges(better),
                differential=dict(cases=8*counts, stats=changes, sha256=digest(path)),
                trial_sha256=raw.hexdigest(), baseline_sha256=digest(folder/"baseline.json"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--stress", action="store_true")
    mode.add_argument("--cumulative", action="store_true")
    args = parser.parse_args()
    if args.stress or args.cumulative:
        data = summarize_stress(args.folder, args.cumulative)
    else:
        data = summarize_campaign(args.folder)
    with args.output.open("x") as stream:
        json.dump(data, stream, indent=2, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    main()
