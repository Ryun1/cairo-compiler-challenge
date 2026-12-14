"""Deterministic bounded division examples and unbounded host oracles."""

from dataclasses import dataclass
from pathlib import Path
from random import Random

R = 1 << 128
K = 1 << 64
LIMIT = 1 << 58
MODULE = "scaled"
HERE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Ratio:
    divisor: int
    up: bool
    bits: int
    constant: int | None = None
    reverse: bool = False
    mode: str = "plain"

    @property
    def rate_max(self):
        if self.constant is not None:
            return self.constant
        return (1 << self.bits) - 1

    @property
    def stages(self):
        if self.divisor >= LIMIT or self.bits > 64:
            return 0
        return 1 if self.rate_max <= self.divisor else 2

    def function(self, name):
        params = ["x: u128"]
        if self.constant is None:
            params.append(f"y: u{self.bits}")
        x = "x + 1" if self.mode == "prefix" else "x"
        y = str(self.constant) if self.constant is not None else "y.into()"
        if self.reverse:
            params.reverse()
            x, y = y, x
        op = "ceil" if self.up else "floor"
        call = f"{op}_ratio({x}, {y}, {self.divisor})"
        result = "Option<u128>"
        if self.mode == "branch":
            result = "u128"
            call = f"match {call} {{ Some(n) => n+1, None => 7 }}"
        return f"pub fn {name}({', '.join(params)}) -> {result} {{ {call} }}"

    def samples(self, rng):
        d = self.divisor
        cap = self.rate_max
        rates = {cap}
        if self.constant is None:
            rates |= {
                0,
                1,
                cap // 2,
                cap - 1,
                *[v for v in (d - 1, d, d + 1) if v <= cap],
            }
        points = set()
        for rate in rates:
            for x in [0, 1, 2, d - 1, d, d + 1, K - 1, K, K + 1, R - 2, R - 1]:
                points.add((x, rate))
            if rate:
                for k in [K, R]:
                    # First x such that the source quotient reaches k.
                    crossing = (
                        (k - 1) * d // rate + 1
                        if self.up
                        else (k * d + rate - 1) // rate
                    )
                    for x in range(crossing - 2, crossing + 2):
                        if 0 <= x < R:
                            points.add((x, rate))
        for _ in range(32):
            points.add(
                (
                    rng.randrange(R),
                    cap if self.constant is not None else rng.randrange(cap + 1),
                )
            )
        return sorted(points)

    def expect(self, x, y):
        if self.mode == "prefix":
            x += 1
            if x == R:
                return OVERFLOW
        amount, residue = divmod(x * y, self.divisor)
        amount += int(self.up and residue != 0)
        if self.mode == "branch":
            if amount == R - 1:
                return OVERFLOW
            return {"ok": amount + 1 if amount < R else 7}
        return {"ok": amount if amount < R else None}


def examples():
    for up in (False, True):
        for bits in (8, 16, 32, 64):
            cap = (1 << bits) - 1
            for index, d in enumerate([2, 10000, LIMIT - 1, cap - 1, cap, cap + 1]):
                if d < LIMIT:
                    yield Ratio(d, up, bits, reverse=bool(index % 2))
        for d in (2, 997, LIMIT - 1):
            for c in sorted({d - 1, d, d + 1, K - 1} - {1}):
                yield Ratio(d, up, 64, c)
        for mode in ("branch", "prefix"):
            for bits in (8, 64):
                yield Ratio(10000, up, bits, mode=mode)
        yield Ratio(LIMIT, up, 64)
        yield Ratio(10000, up, 128)


CASES = {f"rate{i}": r for i, r in enumerate(examples())}
OVERFLOW = {"panic": [int.from_bytes(b"u128_add Overflow", "big")]}


def source():
    original = (HERE.parent / "regions/commission/controls.cairo").read_text()
    return (
        original.split("#[inline(never)]")[0]
        + "\n".join(r.function(k) for k, r in CASES.items())
        + "\n"
    )


def jobs():
    rng = Random(247761)
    for name, r in CASES.items():
        for i, (x, y) in enumerate(r.samples(rng)):
            args = [x] if r.constant is not None else [x, y]
            if r.reverse:
                args.reverse()
            yield {
                "module": MODULE,
                "method": name,
                "id": f"{name}.{i}",
                "args": args,
                "expect": r.expect(x, y),
            }
