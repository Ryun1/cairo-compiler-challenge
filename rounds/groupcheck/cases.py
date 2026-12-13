"""Generate independent single-file callers from language workloads and small controls."""

import re
from pathlib import Path

LANGUAGE = Path(__file__).resolve().parent.parent / "language/workloads.cairo"


def sources():
    text = LANGUAGE.read_text()
    cases = {}
    for name in (
        "iterated",
        "streaming",
        "prefix",
        "signed_change",
        "polynomial",
        "checksum",
    ):
        cases[name] = (
            "pub " + re.search(r"fn " + name + r"\(.*?\n}\n", text, re.DOTALL)[0]
        )
    cases["checksum"] = (
        '#[feature("byte-span")]\nuse core::byte_array::ToByteSpanTrait;\n'
        + cases["checksum"]
    )
    cases["stop"] = """pub fn stop(input: Span<u32>) -> u64 {
    let mut total = 0_u64;
    for value in input {
        if *value == 0 { break; };
        total += (*value).into();
    };
    total
}
"""
    cases["pair"] = """pub fn pair(input: Span<u32>) -> (u64, u64) {
    let mut total = 0_u64;
    let mut last = 0_u64;
    for value in input {
        last = (*value).into();
        total += last;
    };
    (total, last)
}
"""
    cases["manual"] = """pub fn manual(input: Span<u32>) -> u64 {
    let mut sum = 0_u64;
    for value in input {
        match core::gas::withdraw_gas() {
            Some(()) => { sum += (*value).into(); },
            None => { break; },
        };
    };
    sum
}
"""
    cases["scalar"] = """pub fn scalar(mut n: u32) -> u64 {
    let mut total = 0_u64;
    while n > 0 {
        total += n.into();
        n -= 1;
    };
    total
}
"""
    return cases
