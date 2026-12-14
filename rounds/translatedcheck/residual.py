"""Find coincident symbolic continuations and reproduce a selected AP regression."""

from collections import Counter

from laws import CASES, HERE, TYPES, jobs, workloads
from run_translated import SUITE

# isort: split
from compare_user import load, verify
from compiled_pair import image
from layouts import ensure
from linear_sierra import Choice, Linear
from replay_order import Root


def matching(node):
    if not isinstance(node, Choice):
        return 0
    return int(node.yes == node.no) + matching(node.yes) + matching(node.no)


def allocations(raw):
    # In this example both signed sums fit and compare equal. The
    # first two nonzero flags denote successful additions. The third
    # denotes >=. Follow just this fixed success path in either body.
    module = "checks_i128"
    fn = f"{module}::{module}::backadd_i128"
    j = Linear(raw, "i128").abi.function(fn).ordinal
    start, end = [entry[2] for entry in raw["entries"][j : j + 2]]
    code = Root(raw).code
    pc = start
    bumps = []
    tests = 0
    steps = 0
    while pc < end:
        op = code[pc]
        steps += 1
        if op.flags == 8331:
            ensure(tests == 3, "unexpected number of success tests")
            return steps, bumps
        if op.flags == 1031:
            bumps.append((pc - start, op.imm))
        if op.flags == 2566:
            tests += 1
            ensure(op.imm > 0, "backward jump")
            pc += op.imm
        else:
            ensure(op.flags not in (4356, 262, 518), "unexpected control flow")
            pc += op.length
    raise ValueError("missing return")


def run(d):
    for arm in "AB":
        static = Counter()
        for ty in TYPES:
            key = "checks_" + ty
            g = Linear(image(d, arm, key), ty, both_tags=False)
            for name in CASES:
                static[name] += matching(g.root(f"{key}::{key}::{name}_{ty}", "abcd"))
        print(arm, "equal subtrees", dict(+static))
    calls = jobs() + list(workloads())
    transcript = load(HERE / "observations.json.gz")
    adverse = Counter()
    for job, value, a, b in verify(d, calls, transcript):
        if job["id"] == "backadd_i128.8":
            print(job["args"], value)
            ensure(job["args"][:3] == [-(1 << 127), -(1 << 127), 0], "example changed")
            for arm, m in zip("AB", (a, b), strict=True):
                steps, bumps = allocations(image(d, arm, "checks_i128"))
                ensure(m["steps"] == steps, "unexpected instruction count")
                print(arm, m, "AP increments", bumps)
        for metric in a.keys() | b.keys():
            delta = b.get(metric, 0) - a.get(metric, 0)
            if delta > 0:
                name = job["method"].split("_")[0]
                adverse[name, next(iter(value)), metric, delta] += 1
    print("adverse", dict(sorted(adverse.items())))


if __name__ == "__main__":
    run(SUITE.read())
