"""Check named root semantics, all tagged returns, allocations and policy differences."""

import argparse
import gzip
import json
from collections import Counter

from business import expected, samples
from compile_invoices import build, verify
from scenarios import IMAGE, MODES, WIDTHS, cases

# isort: split
from corpus import hash_of, require
from execute import Call, P, Root


def encode(out):
    panic, values, logs = out
    code = None if panic is None else int.from_bytes(panic.encode(), "big")
    return (
        code,
        tuple(x % P for x in values),
        tuple(tuple(x % P for x in row) for row in logs),
    )


def replay(data, w):
    programs = [data["images"][f"ledger_{w}_{mode}"] for mode in MODES]
    roots = [Root(raw) for raw in programs]
    require(all(r.abi == roots[0].abi for r in roots), "entry signatures differ")
    stats = Counter()
    rows = list(samples(w))
    digest = []
    for j, deal in enumerate(cases()):
        entries = [raw["entries"][j][2] for raw in programs]
        successes = 0
        for i, row in enumerate(rows):
            ref = expected(deal, w, row)
            want = encode(ref)
            values = []
            for mode, root, pc in zip(MODES, roots, entries, strict=True):
                vm = Call(root, row)
                vm.pc = pc
                actual = vm.run()
                if actual != want:
                    raise ValueError((w, deal.name, mode, row, ref, actual))
                if i in (0, 1, 65, 129):
                    other = Call(root, row, P - 1)
                    other.pc = pc
                    require(other.run() == want, "nonbinary status changed result")
                    stats["nonbinary"] += 1
                values.append((vm.steps, len(vm.checks)))
                stats[mode + "_steps"] += vm.steps
                stats[mode + "_rc"] += len(vm.checks)
            stats["triples"] += 1
            stats["panic" if want[0] is not None else "normal"] += 1
            if want[0] is None:
                successes += 1
            if want[2]:
                stats["logged"] += 1
                if want[0] is not None:
                    stats["panic_after_log"] += 1
            never, default, always = values
            for alias, compared in (("never", never), ("always", always)):
                if default[0] < compared[0]:
                    stats["faster_than_" + alias] += 1
                if default[0] > compared[0]:
                    stats["slower_than_" + alias] += 1
            if i == 0:
                print(w, deal.name, values, flush=True)
            digest.append((deal.name, want, values))
        require(
            successes and successes < len(rows), "missing success or fault " + deal.name
        )
    print(
        w,
        "words",
        [len(p["words"]) for p in programs],
        "digest",
        hash_of(digest),
        flush=True,
    )
    print(w, dict(sorted(stats.items())), flush=True)
    return stats


def check(data):
    verify(data)
    counts = Counter()
    for w in WIDTHS:
        counts.update(replay(data, w))
    print("total", dict(sorted(counts.items())), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    data = json.loads(gzip.decompress(IMAGE.read_bytes()))
    check(data)
    if args.rebuild:
        fresh = build()
        for key in data.keys() - {"machine"}:
            require(fresh[key] == data[key], "rebuild drift " + key)
