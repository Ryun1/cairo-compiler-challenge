"""Deadline-bounded search and differential test generation. No checkout writes."""
import argparse
import datetime as dt
import hashlib
import json
import random
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from measure import HERE, WORK, PROJECT, ENV, digest, diff, host, parse, revision

SUITES = {
    "starknet": (PROJECT, 87),
    "transfers": (HERE.parents[1] / "workloads/consumer/src/lib.cairo", 2),
    "fees": (HERE / "fees.cairo", 6),
    "division": (HERE.parents[1] / "workloads/division.cairo", 2),
    "hash": (HERE.parents[1] / "workloads/hash.cairo", 1),
    "casts": (HERE.parent / "incremental/scalars.cairo", 3),
}
PRIME = 2**251 + 17 * 2**192 + 1


def generated(seed):
    """Deterministic Cairo with reference values computed outside the compiler."""
    rng = random.Random(seed)
    functions = []
    for index in range(8):
        width = rng.choice([8, 16, 32, 64])
        target = rng.choice([8, 16, 32, 64])
        left, right = rng.randrange(256), rng.randrange(2**width)
        x, y = rng.randrange(PRIME), rng.randrange(PRIME)
        op, op2 = rng.choices("+-*", k=2)
        count = rng.choice((0, 1, 2, 7, 8, 33, 129))
        changing = rng.choice((True, False))
        swap = rng.choice((True, False))
        branch = rng.choice((True, False))
        first, second = ("b", "a") if swap else ("a", "b")
        expected = 0
        a, b = x, y
        for i in range(count):
            if changing and i == 2:
                a = (a + 1) % PRIME
                continue
            if i == 32 and branch:
                break
            u, v = (b, a) if swap else (a, b)
            value = {"+": u+v, "-": u-v, "*": u*v}[op] % PRIME
            if not branch:
                value = {"+": a+b, "-": a-b, "*": a*b}[op2] % PRIME
            expected = (expected + value) % PRIME
        def option(n):
            return f"Some({n})" if n < 2**target else "None"
        update = "if i == 2 { a += 1; continue; }" if changing else ""
        mutable = "mut " if changing else ""
        functions.append(f"""
#[inline(never)]
fn narrow_{index}(x: u8, y: u{width}, take: bool) -> Option<u{target}> {{
    let joined: u128 = if take {{ x.into() }} else {{ y.into() }};
    joined.try_into()
}}
#[inline(never)]
fn sum_{index}({mutable}a: felt252, b: felt252, count: u32, flag: bool) -> felt252 {{
    let mut sum = 0;
    for i in 0..count {{
        {update}
        if i == 32 && flag {{ break; }}
        let t = if flag {{ {first} {op} {second} }} else {{ a {op2} b }};
        sum += t;
    }};
    sum
}}
#[test]
fn case_{index}() {{
    assert!(narrow_{index}({left}, {right}, true) == {option(left)});
    assert!(narrow_{index}({left}, {right}, false) == {option(right)});
    assert!(sum_{index}({x}, {y}, {count}, {str(branch).lower()}) == {expected});
}}
""")
    return "".join(functions)


def write(path, value):
    with path.open("x") as f:
        json.dump(value, f, sort_keys=True)
        f.write("\n")


def rank(base, sample):
    changes = list(diff(base["vm"], sample["vm"]))
    worse = [c for c in changes if c[3] > c[2]]
    return dict(regressions=worse, improved=sum(y < x for _, _, x, y in changes),
                steps_saved=sum(x-y for _, k, x, y in changes if k == "steps"),
                gas_saved=sum(x-y for _, k, x, y in changes if k == "gas"),
                added_statements=sample["statements"] - base["statements"])


def preference(score):
    # Never use a net gain to hide a regressed test or an increase in code size.
    if score["regressions"] or score["added_statements"] > 0:
        return None
    return score["steps_saved"], score["gas_saved"], -score["added_statements"]


def proposals():
    # Sample widely, then refine around the best measured thresholds.
    seen = set()
    best = 120
    for threshold in (120, 144, 96, 180, 72, 220, 48, 300, 32, 400, 16, 512, 8):
        seen.add(threshold)
        best = yield threshold
    for stride in (16, 8, 4, 2, 1):
        todo = set(range(stride, 513, stride)) - seen
        while todo:
            value = min(todo, key=lambda v: (abs(v - best), v))
            todo.remove(value)
            seen.add(value)
            best = yield value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--until", required=True, type=dt.datetime.fromisoformat)
    parser.add_argument("--limit", type=int, help="Cap trials for a smoke run")
    args = parser.parse_args()
    if args.until.tzinfo is None or args.until.timestamp() <= time.time():
        parser.error("Supply a future UTC offset-aware deadline")
    folder = args.folder.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    deadline = args.until.timestamp()
    stop = folder / "STOP"
    binary = WORK / "search"
    tree = WORK / "candidate"
    previous = WORK / "previous"
    def pins():
        return dict(driver=digest(binary), source=digest(Path(__file__)), compiler=revision(tree),
                    previous=revision(previous), runner=digest(previous/"target/release/cairo-test"),
                    driver_source=digest(HERE/"search.rs"), parser=digest(HERE/"measure.py"),
                    suites={k:digest(p) for k,(p,_) in SUITES.items() if k != "starknet"})
    initial = pins()
    write(folder / "manifest.json", dict(until=args.until.isoformat(), start=time.time(),
                                         machine=host(), **initial))
    def run(command, cwd):
        left = deadline - time.time()
        if left < 2 or stop.exists():
            raise TimeoutError
        try:
            return subprocess.check_output(command, cwd=cwd, text=True, env=ENV,
                                           timeout=min(left, 180), stderr=subprocess.STDOUT)
        except subprocess.TimeoutExpired as error:
            if time.time() >= deadline - 1:
                raise TimeoutError from error
            raise

    def sample(threshold, suite):
        path, count = SUITES[suite]
        text = run([binary, str(threshold), path] + (["--starknet"] if suite == "starknet" else []), tree)
        return dict(vm=parse(text, count), statements=int(re.search(r"^statements (\d+)$", text, re.M)[1]))

    def differential(seed, directory):
        path = directory / "generated.cairo"
        source = generated(seed)
        path.write_text(source)
        observed = {}
        for arm in ("AB" if seed % 2 == 0 else "BA"):
            if arm == "A":
                out = run([previous/"target/release/cairo-test", "-s", "--print-resource-usage", path], previous)
            else:
                out = run([binary, "default", path], tree)
            observed[arm] = parse(out, 8)
        changes = list(diff(observed["A"], observed["B"]))
        return dict(seed=seed, sha256=hashlib.sha256(source.encode()).hexdigest(), changes=changes,
                    baseline=observed["A"])

    state = dict(tested=0, generated=0, rejected=0, best={}, status="running")
    def checkpoint():
        state["updated"] = time.time()
        temp = folder/"summary.tmp"
        temp.write_text(json.dumps(state, sort_keys=True, indent=2) + "\n")
        temp.replace(folder/"summary.json")
        print(state["status"], state["tested"], state["generated"], state["rejected"], flush=True)

    checkpoint()
    try:
        baseline = {key:sample("default",key) for key in SUITES}
        write(folder/"baseline.json", baseline)
        thresholds = proposals()
        current = next(thresholds)
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            while time.time() < deadline and not stop.exists():
                if shutil.disk_usage(folder).free < 5 * 1024**3:
                    raise RuntimeError("Disk reserve reached")
                if args.limit is not None and state["tested"] >= args.limit:
                    state["status"] = "limit"
                    break
                if state["generated"] % 10 == 0 and pins() != initial:
                    raise RuntimeError("Input revision changed")
                if current is not None:
                    trial = {}
                    for key in SUITES:
                        try:
                            row = sample(current, key)
                            score = rank(baseline[key], row)
                            trial[key] = dict(**row, score=score)
                            best = state["best"].get(key, dict(rank=[0,0,0], threshold=120))
                            order = preference(score)
                            if order and order > tuple(best["rank"]):
                                state["best"][key] = dict(threshold=current, rank=list(order))
                        except (subprocess.CalledProcessError, ValueError, subprocess.TimeoutExpired) as e:
                            trial[key] = dict(error=str(e), output=str(getattr(e, "output", ""))[-3000:])
                            state["rejected"] += 1
                            if current == 120:
                                raise
                    write(folder/f"threshold-{current:03}.json", trial)
                    state["tested"] += 1
                    try:
                        current = thresholds.send(state["best"].get("starknet", {}).get("threshold",120))
                    except StopIteration:
                        current = None
                seed = state["generated"]
                try:
                    record = differential(seed, Path(tmp))
                except (subprocess.CalledProcessError, ValueError, subprocess.TimeoutExpired) as error:
                    (folder/f"failure-{seed}.cairo").write_text(generated(seed))
                    (folder/f"failure-{seed}.log").write_text(str(getattr(error, "output", error)))
                    raise
                with (folder/"differential.jsonl").open("a") as stream:
                    stream.write(json.dumps(record, sort_keys=True) + "\n")
                state["generated"] += 1
                checkpoint()
        if state["status"] == "running":
            state["status"] = "stopped" if stop.exists() else "deadline"
    except TimeoutError:
        state["status"] = "stopped" if stop.exists() else "deadline"
    except BaseException:
        state["status"] = "hold"
        raise
    finally:
        checkpoint()


if __name__ == "__main__":
    main()
