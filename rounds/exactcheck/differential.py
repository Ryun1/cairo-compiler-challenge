"""Report adverse costs along with wins while checking every observation against source."""

import argparse
import itertools
from collections import Counter
from dataclasses import dataclass

from callers import PATTERNS, outcomes
from study import OUTPUT, build, capture, require, validate

# isort: split
from business import expected, samples
from corpus import relation
from execute import Call, P, Root
from replay_deals import encode
from scenarios import cases


@dataclass(frozen=True)
class Module:
    name: str
    programs: tuple

    @property
    def kind(self):
        return self.name.split("_")[0]

    @property
    def width(self):
        return int(self.name.split("_")[1])

    def actors(self):
        if self.kind in PATTERNS:
            return [None]
        if self.kind == "ledger":
            return cases()
        return [capture.helpers.DEALS[self.kind]]

    def inputs(self):
        if self.kind not in PATTERNS:
            return list(samples(self.width))
        r = 1 << (self.width // 2 - 1)
        edge = (-r, -1, 0, 1, r - 1)
        basic = [(*row[:5], row[-1]) for row in samples(self.width)]
        for factors in itertools.product(edge, repeat=4):
            for flag in (0, 1):
                basic.append((0, *factors, flag))
        return list(dict.fromkeys(basic))

    def compare(self):
        left, right = self.programs
        a, b = Root(left), Root(right)
        require(a.abi == b.abi, "ABI change")
        rows = self.inputs()
        stats = Counter(
            programs=1, old_words=len(left["words"]), new_words=len(right["words"])
        )
        if stats["old_words"] < stats["new_words"]:
            stats["grew"] += 1
        examples = {}
        for j, deal in enumerate(self.actors()):
            for i, row in enumerate(rows):
                result = (
                    outcomes(self.kind, self.width, row)
                    if deal is None
                    else expected(deal, self.width, row)
                )
                want = encode(result)
                calls = []
                for arm, raw, r in zip("AB", (left, right), (a, b), strict=True):
                    vm = Call(r, row)
                    vm.pc = raw["entries"][j][2]
                    answer = vm.run()
                    if answer != want:
                        raise ValueError((self.name, deal, arm, row, want, answer))
                    if i in (0, 1, 65, 129):
                        other = Call(r, row, P - 1)
                        other.pc = raw["entries"][j][2]
                        require(other.run() == want, "nonbinary changed outcome")
                        stats["nonbinary"] += 1
                    calls.append(vm)
                    stats["steps_" + arm] += vm.steps
                    stats["rc_" + arm] += len(vm.checks)
                x, y = calls
                if x.checks != y.checks:
                    stats["changed_rc_trace"] += 1
                if len(x.checks) < len(y.checks):
                    stats["rc_regression"] += 1
                status = "fault" if want[0] is not None else "normal"
                stats[status] += 1
                if want[2]:
                    stats["logged"] += 1
                    if want[0] is not None:
                        stats["logged_fault"] += 1
                if x.steps > y.steps:
                    stats["faster"] += 1
                if x.steps < y.steps:
                    stats["slower"] += 1
                    stats["slower_" + status] += 1
                examples.setdefault(
                    (j, row[-1], status),
                    (x.steps, y.steps, len(x.checks), len(y.checks)),
                )
            if self.kind in ("unsafe", "corner", "halt", "write", "pressure"):
                require(
                    stats["fault"] > 0 and stats["normal"] > 0,
                    "insufficient partial-operation coverage",
                )
        return stats, examples


def check(old, new):
    totals = Counter()
    results = {}
    for key in sorted(old):
        try:
            m = Module(key, (old[key], new[key]))
            stats, examples = m.compare()
            state = relation(*m.programs)
        except Exception as err:
            raise ValueError("replay failed " + key) from err
        totals.update(stats)
        sample = examples.get((0, 1, "normal")) or examples.get((0, 0, "normal"))
        print(
            key,
            state,
            stats["old_words"],
            stats["new_words"],
            sample,
            stats["faster"],
            stats["slower"],
            stats["changed_rc_trace"],
            flush=True,
        )
        results[key] = dict(sorted(stats.items()))
    print("total", dict(sorted(totals.items())), flush=True)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    data = capture.read(OUTPUT)
    validate(data)
    check(data["programs"]["A"], data["programs"]["B"])
    if args.rebuild:
        again = build()
        for key in data.keys() - {"machine"}:
            require(again[key] == data[key], "rebuild drift " + key)
