"""A synthetic scaling test, deliberately separate from the fixed challenge score."""
import argparse
import json
from pathlib import Path
import tempfile

from check import BASE, CONFIG, HERE, WORK, build, digest, execution, git, host, revision, run

PRIME = 2**251 + 17 * 2**192 + 1
PERIODS = (1, 16, 2048)


def generate(period, size=2048):
    if size < 1 or size & (size - 1) or not 1 <= period <= size:
        raise ValueError("Need a power-of-two tree and a valid period")
    # The leftmost level has exactly 'period' different (x + salt) * y leaves.
    exprs = [f"((x + {i % period + 1}) * y)" for i in range(size)]
    values = [((17 + i % period + 1) * 23) % PRIME for i in range(size)]
    add = True
    while len(exprs) > 1:
        op = "+" if add else "*"
        exprs = [f"({a} {op} {b})" for a, b in zip(exprs[::2], exprs[1::2])]
        values = [(a + b if add else a * b) % PRIME for a, b in zip(values[::2], values[1::2])]
        add = not add
    return f"""
#[inline(never)]
fn reduce_{period}(x: felt252, y: felt252) -> felt252 {{
    {exprs[0]}
}}

#[test]
fn period_{period}() {{
    assert!(reduce_{period}(17, 23) == {values[0]});
}}
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Choose a fresh file")
    proof = run("lean", "-DwarningAsError=true", HERE / "Sharing.lean")
    if "sorryAx" in proof or "Reduction.exact_costs" not in proof:
        raise ValueError("Incomplete sharing proof")
    trees = {"A": WORK / "base", "B": WORK / "candidate"}
    if git(trees["A"], "rev-parse", "HEAD") != BASE:
        raise ValueError("Wrong control")
    tools, revisions = {}, {}
    for arm, tree in trees.items():
        tools[arm], revisions[arm] = build(tree, False)
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        program = Path(tmp) / "reductions.cairo"
        program.write_text("".join(map(generate, PERIODS)))
        samples = []
        for arm in CONFIG["order"]:
            output = run(tools[arm]["cairo-test"], "-s", "--print-resource-usage", program)
            vm = execution(output, {f"period_{n}" for n in PERIODS})
            print(arm, vm, flush=True)
            samples.append(dict(arm=arm, vm=vm))
        for a, b in [(0, 3), (1, 2)]:
            if samples[a]["vm"] != samples[b]["vm"]:
                raise ValueError("Unstable resource counts")
        if any(revision(t)["tree"] != revisions[k]["tree"] for k, t in trees.items()):
            raise ValueError("Compiler changed")
        receipt = dict(machine=host(), revisions=revisions, samples=samples,
                       source=digest(program), generator=digest(Path(__file__)),
                       model=digest(HERE / "Sharing.lean"), axioms=proof)
        with args.output.open("x") as f:
            json.dump(receipt, f, indent=2, sort_keys=True)
            f.write("\n")


if __name__ == "__main__":
    main()
