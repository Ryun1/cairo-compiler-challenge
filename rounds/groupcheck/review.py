"""Check complete lowering paths and metering witnesses against the receipt."""

import argparse
import copy
import json
import re
import subprocess
import tempfile
from pathlib import Path

import graph
from graph import require
from meter import inspect
from receipt import (
    COMMIT,
    HERE,
    ORDER,
    TAIL,
    TEMP,
    capture_all,
    files,
    parse,
    sample,
    sources,
)

RECORD = HERE / "programs.json"
CONTROLS = {"manual", "scalar", "checksum"}


def compare(base, current, k):
    require(
        base.name == current.name
        and base.signature(base.params) == current.signature(current.params),
        "typed parameters",
    )
    expected = graph.traces(base, k)
    require(
        expected == graph.traces(current, 1),
        "event, operand, branch, effect or transfer changed",
    )
    return len(expected)


def negatives(base, current, k, record, schedule):
    def reject(check, context):
        try:
            check()
        except ValueError:
            return 1
        raise ValueError("accepted mutation " + context)

    n = 0
    for pos in schedule.sites:
        words = record["words"].copy()
        words[pos] += 1
        n += reject(
            lambda words=words: inspect(dict(record, words=words), current.fid, k),
            "word " + str(pos),
        )
    # Each edited expression, edge or return is independently checked.
    for index, (ops, end) in current.blocks.items():
        for j, (out, expr) in enumerate(ops):
            if expr.startswith(current.name + "("):
                args = list(graph.refs(expr))
                for i, a in enumerate(args):
                    for b in args[:i]:
                        if current.types[a] != current.types[b]:
                            continue
                        changed = copy.deepcopy(current)
                        swap = args.copy()
                        swap[i], swap[args.index(b)] = b, a
                        rewrite = (
                            current.name
                            + "("
                            + ", ".join("v" + str(v) for v in swap)
                            + ")"
                        )
                        changed.blocks[index][0][j] = (out, rewrite)
                        n += reject(
                            lambda changed=changed: compare(base, changed, k),
                            "same-type tail swap",
                        )
            changed = copy.deepcopy(current)
            changed.blocks[index][0][j] = (out, "replaced_" + expr)
            n += reject(lambda changed=changed: compare(base, changed, k), "statement")
        if end[0].startswith("Match"):
            changed = copy.deepcopy(current)
            branch = changed.blocks[index][1]
            branch[1], branch[2] = branch[2], branch[1]
            n += reject(
                lambda changed=changed: compare(base, changed, k), "swapped branch"
            )
        elif end[0].startswith("Return"):
            changed = copy.deepcopy(current)
            changed.blocks[index][1][0] = "Return()"
            n += reject(
                lambda changed=changed: compare(base, changed, k), "dropped return"
            )
    return n


def abi(record, fid):
    types, funcs = parse(record)

    def expand(t):
        return re.sub(r"\[(\d+)\]", lambda m: expand(int(m[1])), types[t])

    [f] = [f for f in funcs.values() if f.signature[0] == fid]
    return [expand(t) for _, t in f.params], [expand(t) for t in f.signature[2]]


def schedules(data):
    require(
        data["revision"]["commit"] == COMMIT and data["sources"] == files(),
        "receipt version",
    )
    require(data["cases"] == sources(), "cases")
    arms = data["programs"]
    require(
        set(arms) == set(ORDER)
        and all(set(g) == set(sources()) for g in arms.values()),
        "coverage",
    )
    require(
        data["samples"] == [sample(p, arms[p]) for p in ORDER],
        "unstable or edited sample",
    )
    result = {}
    totals = {
        "edited": 0,
        "lowered_paths": 0,
        "meter_paths": 0,
        "projected_words": 0,
        "gas_sites": 0,
    }
    for name in sorted(sources()):
        baseline = arms["1"][name]
        mono = graph.unit(baseline["units"], "mono")
        base = graph.unit(baseline["units"], "pre")
        for p in "124":
            k = int(p)
            record = arms[p][name]
            other = graph.unit(record["units"], "mono")
            current = graph.unit(record["units"], "pre")
            require(
                mono == other and current.fid == other.fid,
                "input graph or function changed",
            )
            require(abi(baseline, base.fid) == abi(record, current.fid), "changed ABI")
            if name in CONTROLS:
                require(
                    record
                    == {
                        key: v
                        for key, v in baseline.items()
                        if p == "1" or key != "default_sha256"
                    },
                    "control changed",
                )
                continue
            require(
                all(d == "true" for _, d, _ in mono.types.values()),
                "pending destructor",
            )
            n = compare(base, current, k)
            schedule = inspect(record, current.fid, k)
            result.setdefault(name, {})[k] = schedule
            totals["lowered_paths"] += n
            totals["meter_paths"] += len(schedule.paths)
            totals["projected_words"] += schedule.covered
            totals["gas_sites"] += len(schedule.sites)
            totals["edited"] += negatives(base, current, k, record, schedule)
    print(totals, flush=True)
    return result


def report(result):
    lines = ["case,group,debit,attempt,exit,credit"]
    for name, schedules in result.items():
        for k, s in schedules.items():
            for (i, reason), credit in sorted(s.paths.items()):
                lines.append(f"{name},{k},{s.charge},{i},{reason},{credit}")
    return "\n".join(lines) + "\n"


def lean(result):
    lines = [
        (TAIL / name).read_text()
        for name in ("Transfer.lean", "Checker.lean", "Meter.lean")
    ]
    lines += [
        (HERE / name).read_text().removeprefix("import Std")
        for name in ("Groups.lean", "Charges.lean", "Machine.lean")
    ]
    lines.append("namespace Checked.Groups\nopen Checked.Tail")
    for name, group in result.items():
        for k, s in group.items():
            key = f"image_{name}_{k}"
            words = str(s.words)
            lines.extend(
                [
                    f"def {key} : Meter := ⟨{s.pc},{s.fail},{s.charge},0,{words}⟩",
                    f"theorem header_{name}_{k} : CheckedHeader {s.width} {key} := by decide +kernel",
                ]
            )
            if k > 1:
                require(s.width == group[1].width, "changed input width")
                a = f"image_{name}_1"
                thm = f"boundary_{name}_{k}"
                lines.extend(
                    [
                        f"theorem {thm} : Forced {a} ∧ Forced {key} ∧",
                        f"    (∃ gas < W, {a}.cost ≤ gas ∧ gas < {key}.cost) ∧",
                        f"    (∃ gas < W, {key}.cost ≤ gas ∧ gas < {k}*{a}.cost) :=",
                        f"  crossing {a} {key} {k} (by decide +kernel) header_{name}_1 header_{name}_{k}",
                        f"#print axioms {thm}",
                    ]
                )
    lines.append("end Checked.Groups")
    with tempfile.TemporaryDirectory(dir=TEMP) as folder:
        path = Path(folder) / "Review.lean"
        path.write_text("\n".join(lines))
        output = subprocess.run(
            ["lean", "-M2600", "-j2", "-DwarningAsError=true", path],
            text=True,
            capture_output=True,
            timeout=120,
            check=False,
        )
        require(output.returncode == 0, output.stdout + output.stderr)
        for line in output.stdout.splitlines():
            match = re.fullmatch(r"'.*' depends on axioms: \[(.*)\]", line)
            require(
                match
                and set(match[1].split(", "))
                <= {"Classical.choice", "Quot.sound", "propext"},
                line,
            )
        require(
            output.stdout.count("Checked.Groups.boundary_") == 2 * len(result),
            "missing proofs",
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    TEMP.mkdir(exist_ok=True, parents=True)
    data = json.loads(RECORD.read_text())
    result = schedules(data)
    require(report(result) == (HERE / "prices.csv").read_text(), "schedule drift")
    lean(result)
    if args.rebuild:
        fresh = capture_all()
        for key in ("cases", "programs", "samples", "sources"):
            require(fresh[key] == data[key], "rebuild drift: " + key)
    print(
        "verified",
        len(result) * 3,
        "loop images and",
        len(CONTROLS) * 3,
        "unchanged controls",
    )


if __name__ == "__main__":
    main()
