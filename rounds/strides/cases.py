"""Generate ordered fold consumers with independent visible tails and sentinels."""

WIDTHS = range(2, 10)
KINDS = ("while", "range")


def method(kind, width):
    name = f"read_{kind}_{width}"
    body = "\n".join(
        f"""        let Some(v) = data.get(i{f" + {j}" if j else ""}) else {{ return Err({j}); }};
        let item = *v.unbox();
        if item == 0 {{ return Ok((value, i + {j})); }}
        value = value * 3 + item;"""
        for j in range(width)
    )
    if kind == "while":
        begin = """    let mut i = 0;
    while i < n {"""
        end = f"""        i += {width};
    }};
    Ok((value, i))"""
    else:
        begin = f"""    for k in 0..n {{
        let i = k * {width};"""
        end = f"""    }};
    Ok((value, n * {width}))"""
    return f"""#[inline(never)]
pub fn {name}(data: Span<felt252>, n: usize) -> Result<(felt252, usize), usize> {{
    let mut value = 1;
{begin}
{body}
{end}
}}
"""


def cases(width):
    yield [], 0
    data = [(i * 17 + 3) % 41 + 1 for i in range(4 * width)]
    yield data, 0
    yield data[:width], 1
    yield data, 3
    for k in range(width):
        yield data[:k], 1
        yield data[: 2 * width + k], 4
        before = width + k
        yield [*data[:before], 0], 3


def reference(values, count, width):
    value = 1
    for i in range(count * width):
        if i == len(values):
            return f"Err({i % width})"
        if not values[i]:
            return f"Ok(({value}, {i}))"
        value = value * 3 + values[i]
    return f"Ok(({value}, {count * width}))"


def source():
    code = []
    for kind in KINDS:
        for width in WIDTHS:
            code.append(method(kind, width))
            for i, (values, n) in enumerate(cases(width)):
                data = ", ".join(map(str, [97, 101, *values, 79, 71]))
                expected = reference(values, n, width)
                bound = n * width if kind == "while" else n
                code.append(f"""#[test]
fn {kind}_{width}_{i}() {{
    let xs = array![{data}].span().slice(2, {len(values)});
    assert!(read_{kind}_{width}(xs, {bound}) == {expected});
}}
""")
    return "\n".join(code)


def frames():
    return method("range", 3)
