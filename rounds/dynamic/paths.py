"""Exhaustive branch replay of the three compiled u256 chunk projections.

Memory cells are symbolic over unsigned 32-bit lengths and offsets. Field
equations are solved over canonical residues. Branch hints are untrusted.
Also check that the deterministic hints provide a complete execution.
"""
from dataclasses import dataclass
import re

import z3 as z

P = 2**251 + 17 * 2**192 + 1
RC = 2**128
PANIC = int.from_bytes(b"Index out of bounds", "big")
CELL = r"\[(?:ap|fp) \+ -?\d+\]"
LENGTH, COUNT, HEADER = z.Ints("length count header")
DOMAIN = z.And(0 <= LENGTH, LENGTH < 2**32, 0 <= COUNT, COUNT < 2**32)


def residue(x):
    return z.simplify((x + z.IntVal(0)) % P)


@dataclass
class Ptr:
    segment: str
    offset: object

    def add(self, n):
        return Ptr(self.segment, z.simplify(self.offset + n + z.IntVal(0)))


def plus(x, y):
    if isinstance(x, Ptr):
        assert not isinstance(y, Ptr)
        return x.add(y)
    if isinstance(y, Ptr):
        return y.add(x)
    return residue(x + y)


def solve(dst, right, op):
    if op == "*":
        assert right == 2 and not isinstance(dst, Ptr)
        # The canonical inverse of doubling in an odd prime field.
        return z.simplify(z.If(dst % 2 == 0, dst / 2, (dst + P) / 2))
    assert op == "+"
    if isinstance(dst, Ptr):
        assert isinstance(right, Ptr) and dst.segment == right.segment
        return residue(dst.offset - right.offset)
    return residue(dst - right)


def parse(code):
    program = {}
    pc, hint = 0, None
    for line in code.splitlines():
        if line.startswith("%{ "):
            assert hint is None and line.endswith(" %}")
            hint = line[3:-3].replace("memory", "")
            continue
        op, sep, at = line.partition("; // ")
        assert sep and int(at) == pc
        inc = op.endswith(", ap++")
        op = op.removesuffix(", ap++")
        wide = op.startswith(("jmp rel ", "call rel ", "ap += ")) or re.search(r" [=+*] -?\d+$", op)
        span = 2 if wide else 1
        program[pc] = (op, inc, hint, span)
        hint = None
        pc += span
    assert hint is None
    return program, pc


class Fork(Exception):
    pass


def evaluate(program, begin, choices, remove=None, *, frame=False):
    # The input base is arbitrary. Offsets are relative to that base.
    rc = Ptr("range", 0)
    data = Ptr("array", 0)
    panic = Ptr("panic", 0)
    stack = {-6: rc, -5: data, -4: data.add(2 * LENGTH), -3: COUNT, -2: "caller", -1: "end"}
    if frame:
        stack = {-4: data, -3: data.add(LENGTH), -2: "caller", -1: "end"}
    conditions, honest, positions = [], [], []
    if frame:
        conditions.extend([0 <= HEADER, HEADER < P])
    words = {}
    pc, ap, fp = begin, 0, 0
    count, hints, seen = 0, 0, set()

    def address(cell):
        assert re.fullmatch(CELL, cell)
        return (ap if cell[1] == 'a' else fp) + int(cell[6:-1])

    def put(i, value):
        assert i not in stack and i >= 0
        if isinstance(value, Ptr):
            conditions.append(z.And(value.offset >= 0, value.offset < 2**64))
        stack[i] = value

    def get(arg):
        value = stack[address(arg)] if arg.startswith("[") else z.IntVal(int(arg))
        assert value is not None
        return value

    while pc != "end":
        assert pc in program and pc not in seen
        seen.add(pc)
        op, inc, hint, span = program[pc]
        nxt = pc + span
        if hint is not None and hint.endswith(" = segments.add()"):
            assert hint == "[ap + 0] = segments.add()" and op == "ap += 1"
            put(ap, panic)
            hint = None
        conditional = re.fullmatch(rf"jmp rel (-?\d+) if ({CELL}) != 0", op)
        if conditional:
            if count == len(choices):
                raise Fork()
            take = choices[count]
            count += 1
            cond = conditional[2]
            if hint:
                h = re.fullmatch(rf"({CELL}) = ({CELL}) (<=?) ({CELL}|\d+)", hint)
                assert h and h[1] == cond
                x, y = get(h[2]), get(h[4])
                honest.append((x < y if h[3] == "<" else x <= y) == take)
                # A hint cell may be any field value. It may be observed
                # only by this nonzero test, never by subsequent arithmetic.
                put(address(cond), None)
                hints += 1
            else:
                value = get(cond)
                assert value is not None and not isinstance(value, Ptr)
                conditions.append((value != 0) == take)
            if take:
                nxt = pc + int(conditional[1])
        else:
            assert not hint
            if op.startswith("jmp rel "):
                nxt = pc + int(op[8:])
            elif op.startswith("call rel "):
                put(ap, fp)
                put(ap + 1, nxt)
                ap += 2
                fp = ap
                nxt = pc + int(op[9:])
            elif op == "ret":
                nxt, fp = stack[fp - 1], stack[fp - 2]
            elif op.startswith("ap += "):
                ap += int(op[6:])
            else:
                lhs, rhs = op.split(" = ")
                dst = address(lhs)
                ind = re.fullmatch(rf"\[({CELL}) \+ (\d+)\]", rhs)
                expr = re.fullmatch(rf"({CELL}) ([+*]) ({CELL}|-?\d+)", rhs)
                if ind:
                    base = get(ind[1])
                    assert isinstance(base, Ptr) and base.offset == 0
                    index = int(ind[2])
                    if base.segment == "array":
                        # The header is the only dereference. Prove safety
                        # on this path before exposing its arbitrary value.
                        assert frame and index == 0
                        assert witness(*conditions, LENGTH == 0) is None
                        put(dst, HEADER)
                    elif base.segment == "range":
                        assert stack[dst] is not None
                        assert index == len(positions)
                        positions.append(pc)
                        if pc != remove:
                            conditions.append(z.And(stack[dst] >= 0, stack[dst] < RC))
                    else:
                        assert base.segment == "panic" and index not in words and stack[dst] is not None
                        words[index] = stack[dst]
                elif expr:
                    src = address(expr[1])
                    right = get(expr[3])
                    if dst in stack:
                        assert stack[dst] is not None
                        put(src, solve(stack[dst], right, expr[2]))
                    else:
                        left = stack[src]
                        assert left is not None
                        put(dst, plus(left, right) if expr[2] == "+" else residue(left * right))
                else:
                    put(dst, get(rhs))
        ap += int(inc)
        pc = nxt
    assert fp == "caller" and count == len(choices)
    result = [stack[ap - i] for i in range(3 if frame else 5, 0, -1)]
    assert all(item is not None for item in result)
    return z.And(*conditions), z.And(*honest), result, words, positions, seen, hints, ap


def same(x, y):
    if isinstance(x, Ptr) or isinstance(y, Ptr):
        return (isinstance(x, Ptr) and isinstance(y, Ptr) and
                x.segment == y.segment and x.offset == y.offset)
    return x == y


def matches(actual, expected):
    return z.And(*[same(x, y) for x, y in zip(actual, expected, strict=True)])


def relation(name, result, words, nchecks):
    rc = Ptr("range", nchecks)
    start = Ptr("array", 0)
    cut, end = start.add(COUNT * 2), start.add(LENGTH * 2)
    bounds = [cut, end] if name == "tail" else [start, cut]
    ok = [rc, 0, 0, *bounds]
    if words:
        assert set(words) == {0}
        return z.And(COUNT > LENGTH, words[0] == PANIC,
                     matches(result, [rc, 1, 0, Ptr("panic", 0), Ptr("panic", 1)]))
    if name == "strict":
        return z.Or(z.And(COUNT == LENGTH, matches(result, ok)),
                    z.And(COUNT < LENGTH, matches(result, [rc, 0, 1, 0, 0])))
    return z.And(COUNT <= LENGTH, matches(result, ok))


def witness(*predicates):
    s = z.Solver()
    s.set(timeout=10000)
    s.add(DOMAIN, *predicates)
    status = s.check()
    assert status != z.unknown, s.reason_unknown()
    if status == z.unsat:
        return None
    return [s.model().eval(x, model_completion=True).as_long() for x in (LENGTH, COUNT)]


def verify(code, entries, expected=None):
    program, size = parse(code)
    visited = set()
    report = {}
    for name, begin in entries.items():
        todo, accepted, branches, aps = [()], [], [], set()
        checks, faults, feasible = set(), {}, []
        while todo:
            path = todo.pop()
            try:
                cond, honest, result, words, pos, seen, hints, ap = evaluate(program, begin, path)
            except Fork:
                assert len(path) < 6
                todo.extend((path + (False,), path + (True,)))
                continue
            checks.update(pos)
            visited.update(seen)
            branches.append((path, pos))
            if witness(cond) is None:
                continue
            feasible.append(dict(path=list(map(int,path)), rc=len(pos), hints=hints, ap=ap))
            aps.add(ap)
            assert witness(cond, z.Not(relation(name, result, words, len(pos)))) is None
            assert witness(cond, z.Not(honest)) is None
            accepted.append(z.And(cond, honest))
        # Every input has a valid path with the printed hints.
        assert witness(z.Not(z.Or(*accepted))) is None
        assert len(aps) == 1
        if checks:
            for pc in sorted(checks):
                faults[str(pc)] = None
                for path, pos in branches:
                    if pc not in pos:
                        continue
                    cond, _, out, payload, *_ = evaluate(program, begin, path, pc)
                    constraints = [cond, z.Not(relation(name, out, payload, len(pos)))]
                    if expected is not None:
                        hint = expected["functions"][name]["omitted_rc"][str(pc)]
                        if hint is not None:
                            constraints.extend([LENGTH == hint[0], COUNT == hint[1]])
                    counter = witness(*constraints)
                    if counter is not None:
                        faults[str(pc)] = counter
                        break
        report[name] = dict(paths=len(branches), feasible=feasible, omitted_rc=faults)
    assert visited == set(program)
    checked = dict(words=size, functions=report)
    assert expected is None or checked == expected
    return checked


def exact(code):
    program, size = parse(code)
    todo = [()]
    accepted, aps, visited = [], set(), set()
    correct = z.And(LENGTH != 0, HEADER == LENGTH - 1)
    domain = z.And(0 <= HEADER, HEADER < P)
    while todo:
        path = todo.pop()
        try:
            cond, honest, result, words, pos, seen, hints, ap = evaluate(
                program, 0, path, frame=True)
        except Fork:
            assert len(path) < 3
            todo.extend((path + (False,), path + (True,)))
            continue
        assert not (words or pos or hints)
        assert witness(cond, z.Not(honest)) is None
        assert witness(cond) is not None
        yes = matches(result, [0, Ptr("array", 1), Ptr("array", LENGTH)])
        no = matches(result, [1, 0, 0])
        assert witness(cond, z.Not(z.If(correct, yes, no))) is None
        aps.add(ap)
        visited.update(seen)
        accepted.append(cond)
    assert witness(domain, z.Not(z.Or(*accepted))) is None
    assert len(aps) == 1 and visited == set(program)
    return dict(words=size, paths=len(accepted), ap=aps.pop())
