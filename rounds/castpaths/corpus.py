"""Independent oracles for signed, unsigned and address-like conversion chains."""
from pathlib import Path
import sys

FIELD = (1 << 251) + 17 * (1 << 192) + 1
DOMAINS = {
    **{f"u{w}": (0, 1 << w) for w in (8, 16, 32, 64, 128)},
    **{f"i{w}": (-(1 << (w - 1)), 1 << (w - 1)) for w in (8, 16, 32, 64, 128)},
    "ContractAddress": (0, 1 << 251), "ClassHash": (0, 1 << 251),
}


def decode(tag, raw):
    # Test both canonical lifts, independently of interval-subset selection.
    assert 0 <= raw < FIELD
    lo, hi = DOMAINS[tag]
    lifts = [v for v in (raw, raw - FIELD) if lo <= v < hi]
    assert len(lifts) <= 1
    return lifts[0] if lifts else None


def named(tag):
    return tag.replace("ContractAddress", "addr").replace("ClassHash", "class")


def literal(tag, value):
    if tag in ("ClassHash", "ContractAddress"):
        return f"TryInto::<felt252, {tag}>::try_into({value}).unwrap()"
    return str(value)


def pair(a, b):
    key = f"{named(a)}_{named(b)}"
    sites = f"""
#[inline(never)]
fn direct_{key}(x: {a}) -> Option<{b}> {{
    let raw: felt252 = x.into();
    raw.try_into()
}}
#[inline(never)]
fn success_{key}(raw: felt252) -> Option<{b}> {{
    let _: {a} = raw.try_into()?;
    raw.try_into()
}}
#[inline(never)]
fn failure_{key}(raw: felt252) -> Option<{b}> {{
    if let Some(_) = TryInto::<felt252, {a}>::try_into(raw) {{ return None; }}
    raw.try_into()
}}
"""
    values = {0, 1, 2, FIELD - 1, FIELD - 2, FIELD // 2}
    for tag in (a, b):
        for end in DOMAINS[tag]:
            values.update((end + k) % FIELD for k in (-1, 0, 1))
    groups = {k: [] for k in ("direct", "success", "failure")}
    for raw in sorted(values):
        x, y = decode(a, raw), decode(b, raw)
        for k in groups:
            if k == "direct" and x is None:
                continue
            arg = literal(a, x) if k == "direct" else str(raw)
            out = y if (x is None) == (k == "failure") else None
            want = "None" if out is None else f"Some({literal(b, out)})"
            groups[k].append(f"    assert!({k}_{key}({arg}) == {want});")
    for k, rows in groups.items():
        sites += f"#[test]\nfn test_{k}_{key}() {{\n" + "\n".join(rows) + "\n}\n"
    return sites


def source(left=None):
    return "use starknet::{ContractAddress, ClassHash};\n" + "".join(
        pair(a, b) for a in DOMAINS if left is None or a == left for b in DOMAINS
    )


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(source(*sys.argv[2:]))
