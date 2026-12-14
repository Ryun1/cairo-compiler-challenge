"""Validate a single emitted dynamic bounded division or generate a Lean term."""

import math
import re
from dataclasses import dataclass, replace

P = 2**251 + 17 * 2**192 + 1
R = 2**128
K = 2**64


def require(test, reason):
    if not test:
        raise ValueError(reason)


def nat(n):
    require(type(n) is int and n >= 0, "expected nonnegative integer")
    return n


def offset(n):
    require(type(n) is int and -32768 <= n < 32768, "expected 16-bit offset")
    return n


def interval(text):
    if m := re.fullmatch(r"BoundedInt<([0-9]+), ([0-9]+)>", text):
        return int(m[1]), int(m[2])
    if m := re.fullmatch(r"u(8|16|32|64|128)", text):
        return 0, 2 ** int(m[1]) - 1
    raise ValueError(f"unsupported type {text}")


@dataclass(frozen=True)
class Ref:
    fp: bool
    off: int

    def __post_init__(self):
        offset(self.off)
        require(type(self.fp) is bool, "expected register bit")

    def move(self, k):
        return self if self.fp else ap(self.off - k)

    def lean(self):
        return "⟨" + str(self.fp).lower() + "," + str(self.off) + "⟩"


def ap(n):
    return Ref(False, n)


def reference(text):
    match = re.fullmatch(r"\[(fp|ap) \+ (-?[0-9]+)\]", text)
    require(match, "expected cell reference")
    return Ref(match[1] == "fp", int(match[2]))


def pointer(text):
    match = re.fullmatch(r"(\[.+?\])(?: \+ ([0-9]+))?", text)
    require(match, "unsupported RC pointer")
    return reference(match[1]), offset(int(match[2] or 0))


def register(data):
    require(
        set(data) == {"register", "offset"} and data["register"] in ("AP", "FP"),
        "register",
    )
    return Ref(data["register"] == "FP", data["offset"])


def deref(data):
    require(set(data) == {"Deref"}, "expected dereference")
    return register(data["Deref"])


def json_hint(pc, payload):
    if set(payload) == {"DivMod"}:
        h = payload["DivMod"]
        require(set(h) == {"lhs", "rhs", "quotient", "remainder"}, "divmod fields")
        return (
            nat(pc),
            deref(h["lhs"]),
            deref(h["rhs"]),
            register(h["quotient"]),
            register(h["remainder"]),
        )
    require(set(payload) == {"TestLessThan"}, "hint kind")
    h = payload["TestLessThan"]
    require(
        set(h) == {"lhs", "rhs", "dst"} and set(h["rhs"]) == {"Immediate"},
        "comparison fields",
    )
    return (
        nat(pc),
        deref(h["lhs"]),
        nat(int(h["rhs"]["Immediate"], 16)),
        register(h["dst"]),
    )


def text_hint(pc, text):
    arg = r"memory(\[(?:ap|fp) \+ -?[0-9]+\])"
    if m := re.fullmatch(
        r"%\{ \(" + arg + ", " + arg + r"\) = divmod\(" + arg + ", " + arg + r"\) %\}",
        text,
    ):
        q, r, x, d = map(reference, m.groups())
        return (nat(pc), x, d, q, r)
    m = re.fullmatch(r"%\{ " + arg + " = " + arg + r" < ([0-9]+) %\}", text)
    require(m, "unrecognized hint")
    return (nat(pc), reference(m[2]), int(m[3]), reference(m[1]))


def hint_lean(h):
    if len(h) == 5:
        pc, x, d, q, r = h
        return f".div {nat(pc)} {x.lean()} {d.lean()} {q.lean()} {r.lean()}"
    pc, q, cap, f = h
    return f".test {nat(pc)} {q.lean()} {nat(cap)} {f.lean()}"


def algorithm(xmax, dmin, dmax):
    qmax = xmax // max(1, dmin)
    if (dmax + 1) * R < P:
        return 5, 0
    if (qmax + 1) * R < P:
        return 6, qmax + 1
    return 7, math.isqrt(xmax) + 1


def instruction(dst, a, b, flags):
    return (
        (flags << 48)
        | ((offset(b) + 32768) << 32)
        | ((offset(a) + 32768) << 16)
        | (offset(dst) + 32768)
    )


def template(ptr, i, x, d, k, cap):
    # Encode independently of the Lean word decoder.
    def rc(dst, ap_at, n, inc=True):
        return instruction(
            dst, ptr.move(ap_at).off, i + n, 16384 + 2 * ptr.fp + 2048 * inc
        )

    def shift(src):
        return [instruction(-3, src.off, 1, 18468 + 2 * src.fp), R - cap]

    if k == 5:
        head = [
            rc(4, 0, 0),
            instruction(-1, 3, 1, 18468),
            1,
            instruction(d.move(2).off, -1, -2, 18480 + d.fp),
            rc(-2, 3, 1),
            rc(-1, 4, 2),
        ]
    else:
        head = [
            rc(k - 2, 0, 0),
            rc(k - 2, 1, 1),
            instruction(-2, k - 3, 1, 18468),
            1,
            instruction(d.move(3).off, -2, -3, 18480 + d.fp),
            rc(-3, 4, 2),
        ]
        if k == 7:
            head += [
                instruction(-3, -1, 1, 2566),
                6,
                *shift(d.move(6)),
                instruction(-1, -1, 1, 263),
                4,
            ]
        head += [*shift(ap(-1)), rc(-4, k, 3, False)]
    return (
        *head,
        instruction(-3, d.move(k).off, -2, 16464 + 2 * d.fp),
        instruction(x.move(k).off, -3, -1, 16432 + x.fp),
    )


@dataclass(frozen=True)
class Window:
    types: tuple
    ptr: Ref
    i: int
    x: Ref
    d: Ref
    post: Ref
    j: int
    q: Ref
    r: Ref
    k: int
    pc: int
    hints: tuple
    words: tuple

    @property
    def plan(self):
        (_, hi), (lo, end), _, _ = self.types
        return algorithm(hi, lo, end)

    def check(self):
        (xl, xh), (dl, dh), (ql, qh), (rl, rh) = self.types
        require(0 <= xl <= xh < P and 0 <= dl <= dh <= R and dh > 0, "input intervals")
        require(
            (ql, qh) == (xl // dh, xh // max(dl, 1))
            and qh < R
            and (rl, rh) == (0, dh - 1),
            "output intervals",
        )
        k, cap = self.plan
        require(k == self.k and cap * R < P, "unsafe plan")
        require(
            all(v.fp or v.off < 0 for v in (self.ptr, self.x, self.d))
            and self.ptr not in (self.x, self.d),
            "stack",
        )
        require(
            self.post == self.ptr.move(k)
            and 0 <= self.i
            and self.j == self.i + (3 if k == 5 else 4),
            "builtin output",
        )
        require((self.q, self.r) == (ap(-2), ap(-1)), "result locations")
        expected = [(nat(self.pc), self.x, self.d, ap(k - 2), ap(k - 1))]
        if k == 7:
            expected.append((self.pc + 6, ap(0), cap, ap(-3)))
        require(tuple(expected) == self.hints, "hint PC or operands")
        require(
            all(nat(v) < P for v in self.words)
            and self.words == template(self.ptr, self.i, self.x, self.d, k, cap),
            "wrong words",
        )
        return self

    def lean(self):
        k, cap = self.plan
        plan = {5: ".small", 6: f".quotient {cap}", 7: f".split {cap}"}[k]
        limits = ",".join(f"⟨{nat(l)},{nat(h)}⟩" for l, h in self.types)
        hints = ",".join(map(hint_lean, self.hints))
        words = ",".join(str(nat(n)) for n in self.words)
        return (
            f"⟨⟨{limits}⟩,{plan},{self.ptr.lean()},{nat(self.i)},{self.x.lean()},"
            f"{self.d.lean()},{self.post.lean()},{nat(self.j)},{self.q.lean()},"
            f"{self.r.lean()},{nat(self.k)},{nat(self.pc)},[{hints}],[{words}]⟩"
        )

    def mutations(self):
        for n, w in enumerate(self.words):
            for b in range(64):
                yield replace(
                    self, words=self.words[:n] + (w ^ (1 << b),) + self.words[n + 1 :]
                )
        for index, h in enumerate(self.hints):
            for n, v in enumerate(h):
                bad = v + 1 if type(v) is int else Ref(not v.fp, v.off)
                yield replace(
                    self,
                    hints=self.hints[:index]
                    + (h[:n] + (bad,) + h[n + 1 :],)
                    + self.hints[index + 1 :],
                )
            yield replace(self, hints=self.hints[:index] + self.hints[index + 1 :])
        yield replace(self, k=self.k + 1)
        yield replace(self, q=self.r, r=self.q)
        yield replace(self, j=self.j + 1)
        yield replace(self, d=ap(0))
        yield replace(self, x=self.ptr)
        yield replace(self, types=self.types[:2] + ((0, R), self.types[3]))


def from_row(row, words, hints):
    """Use the format exported by export.rs, and decoded integer class words."""
    ptr, x, d, post, q, r = row["refs"]
    pc, end = nat(row["pc"]), nat(row["end"])
    require(pc < end <= len(words), "word slice")
    picked = tuple(
        json_hint(pos, h) for pos, items in hints if pc <= pos < end for h in items
    )
    return Window(
        tuple(map(interval, row["types"])),
        *pointer(ptr),
        reference(x),
        reference(d),
        *pointer(post),
        reference(q),
        reference(r),
        nat(row["ap"]),
        pc,
        picked,
        tuple(words[pc:end]),
    ).check()
