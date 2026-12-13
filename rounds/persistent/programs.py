"""Generate fresh single-file inputs. Sizes denote explicit source entries."""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def table(n):
    items = ", ".join(map(str, range(n)))
    return f"pub fn call() -> Array<felt252> {{\n array![{items}]\n}}\n"


def ladder(n):
    steps = "\n".join("    let x = turn(x, scale);" for _ in range(n))
    return f"""#[inline(always)]
fn turn(v: felt252, scale: felt252) -> felt252 {{
    v * scale + 7
}}

pub fn chain(x: felt252, scale: felt252) -> felt252 {{
{steps}
    x
}}
"""


def portfolio(n):
    entries = ",\n".join(
        f"        Transfer {{ recipient, amount: u256 {{ high: 0, low: {i + 1} }} }}"
        for i in range(n))
    return f"""use starknet::ContractAddress;

#[derive(Copy, Drop, Serde)]
pub struct Transfer {{
    recipient: ContractAddress,
    amount: u256,
}}

pub fn transfers(recipient: ContractAddress) -> Array<Transfer> {{
    array![
{entries}
    ]
}}
"""


def inputs():
    return dict(table32=table(32), table1024=table(1024), table4096=table(4096),
                portfolio512=portfolio(512), ladder2048=ladder(2048),
                guards=(HERE / "guards.cairo").read_text().partition("#[test]")[0],
                codec=(HERE.parent / "arrayproof/codec.cairo").read_text().partition("#[test]")[0])
