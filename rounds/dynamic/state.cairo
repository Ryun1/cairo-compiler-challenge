#[inline(never)]
pub fn state(
    mut packet: Span<felt252>, state: Array<u32>,
) -> (Array<u32>, Option<Span<felt252>>) {
    let Some(data): Option<Span<felt252>> = Serde::deserialize(ref packet) else {
        return (state, None);
    };
    if packet.is_empty() { (state, Some(data)) } else { (state, None) }
}

#[inline(never)]
pub fn different(
    mut packet: Span<felt252>, left: Array<u32>, right: Array<u32>,
) -> (Array<u32>, Option<Span<felt252>>) {
    let Some(data): Option<Span<felt252>> = Serde::deserialize(ref packet) else {
        return (left, None);
    };
    if packet.is_empty() { (left, Some(data)) } else { (right, None) }
}

#[inline(never)]
pub fn swap(
    mut packet: Span<felt252>, left: Array<u32>, right: Array<u32>,
) -> (Array<u32>, Array<u32>, Option<Span<felt252>>) {
    let Some(data): Option<Span<felt252>> = Serde::deserialize(ref packet) else {
        return (left, right, None);
    };
    if packet.is_empty() { (left, right, Some(data)) } else { (right, left, None) }
}

#[cfg(test)]
fn fixture(data: Span<felt252>, expected: Option<Span<felt252>>, trailing: bool) {
    let (mut state_out, result) = state(data, array![17]);
    assert!(result == expected);
    state_out.append(42);
    assert!(state_out == array![17, 42]);
    let (mut selected, second) = different(data, array![11], array![13]);
    assert!(second == expected);
    let target = if trailing { 13 } else { 11 };
    selected.append(23);
    assert!(selected == array![target, 23]);
    let (a, b, result) = swap(data, array![11], array![13]);
    assert!(result == expected);
    assert!(a == array![target]);
    assert!(b == array![24 - target]);
}

#[cfg(test)]
#[test]
fn empty() {
    fixture(array![].span(), None, false);
}

#[cfg(test)]
#[test]
fn complete() {
    fixture(array![0].span(), Some(array![].span()), false);
    fixture(array![2, 3, 5].span(), Some(array![3, 5].span()), false);
}

#[cfg(test)]
#[test]
fn short() {
    fixture(array![1].span(), None, false);
    fixture(array![2, 3].span(), None, false);
}

#[cfg(test)]
#[test]
fn malicious() {
    fixture(array![-1, 4].span(), None, false);
    fixture(array![0x100000001, 4].span(), None, false);
    fixture(array![0xffffffff, 4].span(), None, false);
}

#[cfg(test)]
#[test]
fn extra() {
    fixture(array![0, 3].span(), None, true);
    fixture(array![1, 4, 5].span(), None, true);
}
