"""Extract complete typed functions and prove their static placement."""

from bisect import bisect_right
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from itertools import accumulate, pairwise

from snapshot import require

P = 2**251 + 17 * 2**192 + 1


def render(xs):
    return "[" + ",".join(str(x) for x in xs) + "]"


def product(values):
    a, *tail = values
    return f"(.pair {a} {product(tail)})" if tail else a


def render_type(types, k):
    name, args = types[k]
    if name == "Struct":
        if not args:
            return ".empty"
        return "(.wrapper " + product([render_type(types, n) for n in args]) + ")"
    tag = {
        "RangeCheck": "rc",
        "GasBuiltin": "gas",
        "felt252": "felt",
        "u128": "u128",
        "u32": "u32",
        "u16": "u16",
        "Enum": "either",
        "Snapshot": "snapshot",
        "Array": "array",
    }[name]
    fields = [render_type(types, n) for n in args]
    return "(." + " ".join([tag, *fields]) + ")" if args else "." + tag


@dataclass
class Selected:
    number: int
    path: list
    header: str
    segments: dict
    record: dict

    def contains(self, pc):
        return any(
            start <= pc < start + len(code) for start, code in self.segments.items()
        )


def locate(record, selected):
    data = record["class"]
    sizes = data["bytecode_segment_lengths"]
    starts = list(accumulate(sizes, initial=0))[:-1]
    words = [int(x, 16) for x in data["bytecode"]]
    count = len(starts)
    require(sum(sizes) == len(words) and all(s > 0 for s in sizes), "invalid segments")
    require(
        [(i, p) for i, _, p in record["functions"]] == list(enumerate(starts)),
        "function offsets",
    )
    entry = record["entry"]
    [external] = [
        e
        for e in data["entry_points_by_type"]["EXTERNAL"]
        if e["selector"] == record["selector"]
    ]
    require(external["offset"] == starts[entry], "external entry")

    def owner(pc):
        require(0 <= pc < len(words), "bad PC")
        return bisect_right(starts, pc) - 1

    edges = defaultdict(dict)
    for _, pc, end, t in record["calls"]:
        s = owner(pc)
        require(
            0 <= t < count and owner(end - 1) == s and pc + 2 == end, "call ownership"
        )
        require(
            words[pc] == 0x1104800180018000 and (pc + words[pc + 1]) % P == starts[t],
            "call target",
        )
        edges[s].setdefault(
            t, [starts[s], sizes[s], pc, words[pc], words[pc + 1], starts[t]]
        )
    owners = Counter(owner(row["pc"]) for row in record["rows"])
    require(owners[selected] > 0, "missing divisions")
    paths = deque([[entry]])
    visited = set()
    while paths:
        path = paths.popleft()
        tail = path[-1]
        if tail in visited:
            continue
        visited.add(tail)
        if tail == selected:
            break
        paths.extend([*path, n] for n in sorted(edges[tail]))
    else:
        raise ValueError("not reachable")
    reached = set()
    pending = [selected]
    while pending:
        f = pending.pop()
        if f not in reached:
            reached.add(f)
            pending.extend(edges[f])
    segments = {
        starts[k]: words[starts[k] : starts[k] + sizes[k]] for k in sorted(reached)
    }
    route = render(
        "⟨" + ",".join(map(str, edges[s][t])) + "⟩" for s, t in pairwise(path)
    )
    layouts = record["layouts"]
    types = {i: (name, refs) for i, name, refs, _ in layouts}
    require(len(types) == len(layouts), "duplicate type")
    [(_, args, ret)] = [f for f in record["signatures"] if f[0] == selected]
    params = render(render_type(types, k) for k in args)
    returns = render(render_type(types, k) for k in ret)
    header = f"⟨{record['selector']},{external['offset']},{route},{params},{returns}⟩"
    return Selected(selected, path, header, segments, record)
