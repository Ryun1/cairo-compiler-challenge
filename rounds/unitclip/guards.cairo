use core::num::traits::CheckedSub;

#[inline(never)]
fn optional_front(s: Span<felt252>) -> Option<Span<felt252>> {
    Some(s.slice(1, s.len().checked_sub(1)?))
}

#[inline(never)]
fn last(mut s: Span<felt252>) -> Option<(felt252, Span<felt252>)> {
    let original = s;
    let end = *s.pop_back()?;
    Some((end, original.slice(0, original.len() - 1)))
}

#[test]
fn optional_empty() {
    let empty = array![0, 1].span().slice(1, 0);
    assert!(optional_front(empty).is_none());
    assert!(last(empty).is_none());
}

#[test]
fn shared() {
    let mut words = array![1, 2, 3, 4];
    let original = words.span();
    let rest = optional_front(original).unwrap();
    let (end, before) = last(original).unwrap();
    words.append(5);
    assert!(end == 4);
    assert!(before == array![1, 2, 3].span() && rest == array![2, 3, 4].span());
    assert!(original == array![1, 2, 3, 4].span() && words.len() == 5);
}

#[inline(never)]
fn mismatch(s: Span<u64>, other: Span<u64>) -> Span<u64> {
    s.slice(1, other.len() - 1)
}

#[test]
fn other_count() {
    let a = array![1, 2, 3, 4].span();
    let b = array![10, 11].span();
    assert!(mismatch(a, b) == array![2].span());
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn other_long() {
    let _ = mismatch(array![1].span(), array![1, 2].span());
}

#[test]
#[should_panic(expected: ('u32_sub Overflow',))]
fn other_empty() {
    let _ = mismatch(array![1, 2].span(), array![].span());
}

#[inline(never)]
fn shift(s: Span<u8>, from: u32) -> Span<u8> {
    s.slice(from, s.len() - 1)
}

#[test]
fn variable_offset() {
    let x = array![11, 12, 13].span();
    assert!(shift(x, 1) == array![12, 13].span());
    assert!(shift(x, 0) == array![11, 12].span());
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn wrong_offset() {
    let _ = shift(array![1, 2].span(), 2);
}

#[inline(never)]
fn clip(s: Span<u64>) -> Span<u64> {
    s.slice(2, s.len() - 2)
}

#[test]
fn other_width() {
    assert!(clip(array![9, 3, 2].span()) == array![2].span());
}

#[test]
#[should_panic(expected: ('u32_sub Overflow',))]
fn insufficient() {
    let _ = clip(array![9].span());
}

#[inline(never)]
fn examine(s: Span<u8>) -> (u32, Span<u8>) {
    let n = s.len() - 1;
    (n, s.slice(1, n))
}

#[test]
fn exposed_count() {
    assert!(examine(array![4, 5, 6].span()) == (2, array![5, 6].span()));
}

#[inline(never)]
fn nested(s: Span<Array<u64>>) -> Span<Array<u64>> {
    s.slice(1, s.len() - 1)
}

#[test]
fn nested_span() {
    let mut data = array![array![44], array![1, 2], array![3]];
    let rest = nested(data.span());
    data.append(array![4]);
    assert!(rest.len() == 2 && rest.at(0) == @array![1, 2] && rest.at(1) == @array![3]);
}

#[inline(never)]
fn observed(s: Span<felt252>, limit: u32) -> Span<felt252> {
    let n = s.len() - 1;
    assert!(n <= limit, "above limit");
    s.slice(1, n)
}

#[test]
#[should_panic(expected: ("above limit",))]
fn observer() {
    let _ = observed(array![1, 2, 3].span(), 1);
}
