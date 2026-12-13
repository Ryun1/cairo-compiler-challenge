"""A shared typed description determines sources and independent semantics."""

from dataclasses import dataclass
from itertools import product

WIDTHS = (8, 16, 32, 64, 128)


@dataclass(frozen=True)
class Example:
    widths: tuple
    # Operand numbers use the natural parameter order, opening first.
    charges: tuple
    prepared: bool = False
    control: bool = False

    def source(self):
        params = ", ".join(f"x{i}: u{w}" for i, w in enumerate(self.widths))
        lines = [
            f"pub fn debit({params}) -> u256 {{",
            "    let balance: u256 = x0.into();",
        ]
        if self.prepared:
            lines.extend(
                f"    let a{i}: u256 = x{i}.into();" for i in range(1, len(self.widths))
            )
        for i in self.charges:
            amount = f"a{i}" if self.prepared else f"x{i}.into()"
            lines.append(f"    let balance = balance - {amount};")
        return "\n".join([*lines, "    balance", "}", ""])


def examples():
    table = {
        f"u{a}_u{b}": Example((a, b, b, b), (1, 2, 3))
        for a, b in product(WIDTHS, repeat=2)
    }
    table.update(
        mixed=Example((16, 128, 8, 32, 64, 16), (1, 2, 3, 4, 5)),
        prepared=Example((128, 32, 16, 8, 64), (1, 3, 2, 4), prepared=True),
        repeated=Example((64, 128, 8, 64), (3, 1, 2, 1, 1, 3)),
        limit=Example((128, 128), (1,) * 256),
        two=Example((128, 128, 128), (1, 2), control=True),
        alias=Example((64, 64, 64), (1, 0, 2), control=True),
    )
    return table
