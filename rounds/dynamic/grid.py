"""Generate independent expectations for direct u256 splits and malformed packet lengths."""
from pathlib import Path

HERE = Path(__file__).resolve().parent


def pieces():
    text = (HERE / "chunks.cairo").read_text()
    for n in (0, 1, 3, 6):
        elements = [7 + (i + 1) * 2**128 for i in range(n)]
        def span(xs):
            return "array![" + ", ".join(map(str, xs)) + "].span()"
        for k in (0, 1, 2, 3, 5, 6, 7, 2**32 - 1):
            if k <= n:
                full = "Some(front)" if k == n else "None"
                text += f"""
#[test]
fn valid_{n}_{k}() {{
    let input: Span<u256> = {span(elements)};
    let front: Span<u256> = {span(elements[:k])};
    let back: Span<u256> = {span(elements[k:])};
    assert!(head(input, {k}) == Some(front));
    assert!(tail(input, {k}) == Some(back));
    assert!(strict(input, {k}) == {full});
    assert!(live(input, {k}) == Some((front, back)));
    assert!(count_only(input, {n-k}, {k}) == {k});
}}
"""
            else:
                for fn in ("head", "tail", "strict"):
                    text += f"""
#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn bad_{fn}_{n}_{k}() {{
    let _ = {fn}({span(elements)}, {k});
}}
"""
    return text + """
#[test]
fn observers() {
    let data: Span<u256> = array![2, 3, 9].span();
    assert!(changed(data, 2, 4).is_none());
    assert!(different(data, array![3].span(), 2).is_none());
    assert!(changed(data, 2, 3) == Some(array![2, 3].span()));
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn nonzero_offset() {
    let _ = nonzero(array![5].span(), 1);
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn suffix_outside() {
    let _ = changed(array![5, 6, 7].span(), 2, 1);
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn suffix_other_view() {
    let _ = different(array![5, 6].span(), array![7, 8, 9].span(), 1);
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn offset_overflow() {
    count_only(array![5, 6].span(), 0xffffffff, 1);
}
"""


def packets():
    text = (HERE / "guards.cairo").read_text()
    for n in (0, 1, 3, 6):
        elems = [i - 3 for i in range(n)]
        def span(xs):
            return "array![" + ", ".join(map(str, xs)) + "].span()"
        for i, nwords in enumerate((0, 1, 2, 3, 5, 6, 7, 2**32 - 1, 2**32, 2**32 + n, -1)):
            ok = nwords == n
            fits = 0 <= nwords <= n
            data = span(elems)
            residual = span(elems[nwords:]) if fits else data
            expected = f"Some({data})" if ok else "None"
            typed = f"Ok({data})" if ok else ("Err(9)" if fits else "Err(7)")
            text += f"""
#[test]
fn packet_{n}_{i}() {{
    let mut input = {span([nwords,*elems])};
    assert!(exact(input) == {expected});
    assert!(distinct(input) == {typed});
    assert!(inspect(ref input) == {expected});
    assert!(input == {residual});
}}
"""
    return text


def solo():
    text = (HERE / "chunks.cairo").read_text()
    for name in ("head", "tail", "strict"):
        for n in (0, 2, 3, 4):
            panic = "" if n <= 3 else "#[should_panic(expected: ('Index out of bounds',))]"
            text += f"""
#[test]
{panic}
fn case_{name}_{n}() {{
    let _ = {name}(array![4,5,6].span(), {n});
}}
"""
    return text + """
#[test]
fn case_width() {
    assert!(count_only(array![4,5,6].span(), 1, 1) == 1);
}
"""
