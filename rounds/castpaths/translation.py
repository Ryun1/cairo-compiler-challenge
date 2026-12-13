"""All eligible direct primitive casts. Replay every lowered CASM path.

This checker consumes the textual disassembly produced by sierra-compile. It
does not assume hints are honest. Each branch variable is a fresh symbol.
"""
from collections import Counter
from copy import deepcopy
from pathlib import Path as File
import re
import sys

from corpus import DOMAINS, named

HERE = File(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "serde"))
from replay import Path, const, offset, plus, require, var

H = 1 << 128
LABELS = [(a, b) for a in DOMAINS for b in DOMAINS if a == b or (
    a[0] in "iu" and b[0] in "iu" and not (a.startswith("i") and b == "u128")
)]


def source():
    src = "use starknet::{ContractAddress, ClassHash};\n"
    for a, b in LABELS:
        src += f"""
#[inline(never)]
pub fn from_{named(a)}_to_{named(b)}(x: {a}) -> Option<{b}> {{
    let raw: felt252 = x.into();
    raw.try_into()
}}
"""
    return src


def words(op):
    if op.startswith(("jmp rel ", "ap += ")):
        return 2
    # Indirect accesses and register moves have no immediate word.
    return 1 + int(bool(re.search(r"(?: = | \+ )-?\d+$", op)))


def paths(ops, partial):
    code, i = {}, 0
    for line in ops:
        if line.startswith("%{"):
            continue
        require(line.endswith(";"))
        op = line[:-1].removesuffix(", ap++")
        code[i] = op, int(line.endswith(", ap++;")), i + words(op)
        i += words(op)
    mem = {-3: var("x"), -2: var("fp"), -1: var("pc")}
    if partial:
        mem[-4] = var("rc")
    todo = [((), Path(pc=0, memory=mem))]
    out, seen = {}, set()
    while todo:
        branch, p = todo.pop()
        while True:
            i = p.pc
            require(i not in p.seen, "loop")
            seen.add(i)
            p.seen.add(i)
            op, inc, p.pc = code[i]
            if op == "ret":
                require(not inc and not p.writes and not p.reads and branch not in out)
                if partial:
                    require(offset(p.memory[p.ap - 3], "rc") == len(p.check))
                out[branch] = (p.memory[p.ap - 2], p.memory[p.ap - 1], tuple(p.check), p.ap)
                break
            jump = re.fullmatch(r"jmp rel (\d+)( if \[ap \+ 0\] != 0)?", op)
            if jump:
                if jump[2]:
                    require(inc and len(branch) < 2)
                    p.put("[ap + 0]", var(f"hint{len(branch)}"))
                    alternate = deepcopy(p)
                    alternate.ap += inc
                    todo.append((branch + (False,), alternate))
                    branch += (True,)
                else:
                    require(not inc)
                p.pc = i + int(jump[1])
            elif op.startswith("ap += "):
                require(not inc and op == "ap += 1")
                p.ap += 1
            else:
                require(p.equation(op))
            p.ap += inc
    require(seen == set(code))
    return out


def expected(a, b):
    (s, t), (lo, hi) = DOMAINS[a], DOMAINS[b]
    require(s < hi and lo < t)
    above, below = t > hi, s < lo
    x = var("x")
    if not above and not below:
        return {(): (const(0), x, (), 2)}, []
    require(t - s <= H)
    checks = []
    hints = []
    if below:
        checks.append(plus(x, const(-lo)))
    if above:
        checks.append(plus(x, const(H - hi)))
    ge = lambda bound: f"{H} <= (memory[fp + -3] + {-bound}) % PRIME"
    lt = lambda bound, size: f"(memory[fp + -3] + {-bound}) % PRIME < {size}"
    if above and below:
        hints = [lt(lo, hi - lo), lt(lo, H)]
    else:
        hints = [ge(hi) if above else lt(lo, H)]
    tests = { (True,): (const(0), x, tuple(checks)) }
    if above:
        fail = (False, True) if below else (False,)
        tests[fail] = (const(1), const(0), (plus(x, const(-hi)),))
    if below:
        fail = (False, False) if above else (False,)
        tests[fail] = (const(1), const(0), (plus(x, const(H - lo)),))
    return tests, [f"%{{ memory[ap + 0] = {h} %}}" for h in hints]


def check(lines, spec, hints):
    partial = bool(hints)
    observed = paths(lines, partial)
    require(len(observed) == len(spec))
    require([line for line in lines if line.startswith("%{")] == hints)
    for branch, outcome in observed.items():
        require(spec[branch] == (outcome[:-1] if partial else outcome), branch, spec, outcome)
    return {branch: outcome[-1] for branch, outcome in observed.items()}


def validate(sierra, casm, mutate):
    labels = re.findall(r"^typed::typed::from_(\w+)_to_(\w+)@F(\d+)\(", sierra, re.M)
    require(labels == [(named(a), named(b), str(i)) for i, (a, b) in enumerate(LABELS)])
    code = iter(casm.splitlines())
    counters = Counter()
    for i, (a, b) in enumerate(LABELS):
        body = sierra.split(f"\nF{i}:\n")[1].split(f"\nF{i + 1}:\n")[0]
        spec, hints = expected(a, b)
        require("_try_from_felt252(" not in body and "u128s_from_felt252(" not in body)
        if a != b:
            kind = "downcast" if hints else "upcast"
            require(f"{kind}<{a}, {b}>(" in body, a, b)
        segment = []
        for _ in range(1 + bool(hints)):
            while True:
                op = next(code)
                segment.append(op)
                if op == "ret;":
                    break
        ap = check(segment, spec, hints)
        counters[f"{len(hints)}_hints"] += 1
        counters["paths"] += len(spec)
        if mutate:
            for n, line in enumerate(segment):
                for token in re.finditer(r"-?\d+", line):
                    for adjust in (-1, 1):
                        replacement = str(int(token[0]) + adjust)
                        new = line[:token.start()] + replacement + line[token.end():]
                        changed = segment[:n] + [new] + segment[n + 1:]
                        try:
                            require(ap == check(changed, spec, hints))
                        except (KeyError, ValueError):
                            counters["mutations"] += 1
                            continue
                        raise ValueError((a, b, line, new))
    require(not list(code))
    return dict(counters)


if __name__ == "__main__":
    root = File(sys.argv[1])
    print(validate((root / "typed.sierra").read_text(), (root / "typed.casm").read_text(), True))
