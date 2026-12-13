"""Validate the PC/AP projection of emitted CASM and exact gas operations.

Cover all outcomes of JNZ, including infeasible branches. Outside the
metering slice leave values uninterpreted. Reject unrecognised control.
"""

from graph import require


def op(flags, a, b, c):
    require(all(-32768 <= i < 32768 for i in (a, b, c)), "offset overflow")
    return (flags << 48) + ((c + 32768) << 32) + ((b + 32768) << 16) + a + 32768


CALL = op(4356, 0, 1, 1)
RET = op(8331, -2, -1, -1)
W = 2**128


def meter(width, pc, fail, cost):
    rc = -width - 2
    check = op(16386, -1, rc, 0)
    require(0 < cost < W and fail >= pc + 10, "invalid meter")
    return [
        op(2566, 0, -1, 1),
        7,
        op(18470, 0, rc + 1, 1),
        W - cost,
        check,
        op(263, -1, -1, 1),
        fail - pc - 5,
        op(18469, rc + 1, 0, 1),
        cost,
        check,
    ]


def move(base, offset, value):
    require(base in ("fp", "ap"), "reference")
    if value:
        return [op(18470 if base == "fp" else 18468, 0, offset, 1), value]
    return [op(18442 if base == "fp" else 18450, 0, -1, offset)]


def step(words, pc):
    """Overapproximate only the local next PC and AP increment."""
    code = words[pc] >> 48
    nextpc = pc + (2 if code & 4 else 1)
    if code in (263, 518, 2566):
        dest = pc + words[pc + 1]
        require(dest >= nextpc, "unexpected back edge")
        return ([dest] if code == 263 else [nextpc, dest]), int(code == 2566)
    if code == 1031:
        require(words[pc + 1] >= 0, "negative AP")
        return [nextpc], words[pc + 1]
    require(
        code
        in (
            16385,
            16386,
            18432,
            18434,
            18438,
            18442,
            18450,
            18468,
            18469,
            18470,
            18473,
            18480,
            18482,
            18504,
            18506,
        ),
        "unsupported CASM",
    )
    return [nextpc], int(bool(code & 2048))


class Projection:
    def __init__(self, words, funcs):
        self.words = words
        self.functions = {
            "function_call<user@[" + f.signature[0] + "]>": f for f in funcs.values()
        }

    def helper(self, f, seen):
        """Allow only straight, acyclic and gas-free panic builders."""
        pc = f.trace[0][1]
        require(pc not in seen, "cyclic helper")
        seen = seen | {pc}
        ap = 0
        for i, (row, (_, start, end, _, _)) in enumerate(
            zip(f.rows, f.trace, strict=True)
        ):
            if row.op in self.functions:
                dest = self.functions[row.op]
                require(
                    self.words[start:end] == [CALL, dest.trace[0][1] - start],
                    "helper target",
                )
                ap += 2 + self.helper(dest, seen)
            elif row.op == "return":
                require(
                    i == len(f.rows) - 1 and self.words[start:end] == [RET],
                    "helper return",
                )
                return ap
            else:
                require("gas" not in row.op, "gas helper")
                while start < end:
                    [start], inc = step(self.words, start)
                    ap += inc
                require(start == end, "helper boundary")
        raise ValueError("unterminated helper")

    def deltas(self, f, i):
        """Check exact edge set for this row. Return AP deltas by branch."""
        _, start, end, args, out = f.trace[i]
        row = f.rows[i]
        seq = self.words[start:end]
        if row.op == "return":
            require(seq == [RET], "return encoding")
            return []
        targets = [
            f.trace[dst if dst is not None else i + 1][1] for dst, _ in row.branches
        ]
        require(len(set(targets)) == len(targets), "overlapping exits")
        if row.op in self.functions:
            g = self.functions[row.op]
            require(
                seq == [CALL, g.trace[0][1] - start] and targets == [end],
                "call target or fallthrough",
            )
            if g is f:
                require(
                    f.rows[i + 1].op == "return"
                    and row.branches == ((None, f.rows[i + 1].args),)
                    and out == [f.trace[i + 1][3]],
                    "tail return not direct",
                )
                # The recursive AP change is unknown. The next and final row
                # must return the exact output tuple directly from the stack.
                return [None]
            require(not args and not g.params, "unexpected helper")
            return [2 + self.helper(g, set())]
        if start == end:
            require(targets == [end], "empty transfer")
            return [0]
        # Disallow jumping to an immediate cell. Every instruction in the
        # interval must be reached and every exit must have one AP change.
        pcs = set()
        ptr = start
        while ptr < end:
            pcs.add(ptr)
            ptr += 2 if (self.words[ptr] >> 48) & 4 else 1
        require(ptr == end, "broken instruction")
        work, visited, exits = [(start, 0)], set(), {}
        while work:
            ptr, ap = work.pop()
            if ptr >= end:
                require(exits.setdefault(ptr, ap) == ap, "inconsistent AP at exit")
                continue
            require(ptr in pcs, "jump inside instruction")
            visited.add(ptr)
            edges, inc = step(self.words, ptr)
            work.extend((dest, ap + inc) for dest in edges)
        require(pcs == visited and set(targets) == set(exits), "PC discrepancy")
        return [exits[t] for t in targets]
