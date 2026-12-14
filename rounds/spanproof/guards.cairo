#[inline(never)]
fn whole(data: Span<u256>) -> Span<u256> {
    data.slice(0, data.len())
}

#[inline(never)]
fn width(data: Span<u256>, from: u32, count: u32) -> u32 {
    data.slice(from, count).len()
}

#[inline(never)]
fn other(a: Span<u32>, b: Span<u32>) -> Span<u32> {
    b.slice(0, a.len())
}

#[inline(never)]
fn mixed(data: Span<u32>, first: u32, count: u32, branch: bool) -> Span<u32> {
    let window = data.slice(first, count);
    if branch {
        window.slice(0, count)
    } else {
        window.slice(0, data.len())
    }
}

#[inline(never)]
fn failure(ref raw: Span<felt252>) -> Option<Span<felt252>> {
    Serde::deserialize(ref raw)
}

#[inline(never)]
fn nested(value: u32, left: u32, right: u32) -> (u32, u32, u32) {
    let mut all = array![left, right, value, right, left];
    let before = all.span().slice(1, 3);
    all.append(42);
    let mut sub = before.slice(1, 2);
    (*sub.pop_front().unwrap(), *sub.pop_back().unwrap(), *all.at(5))
}

#[inline(never)]
fn parse(head: felt252, body: felt252, tail: felt252) -> Option<u8> {
    let mut data = array![head, body, tail].span().slice(1, 1);
    Serde::deserialize(ref data)
}

#[test]
fn identities() {
    let data: Span<u256> = array![1, 2, 3, 4, 5].span();
    assert!(whole(data) == data);
    assert!(whole(array![].span()).is_empty());
    assert!(width(data, 5, 0) == 0);
    assert!(width(data, 1, 4) == 4);
}

#[test]
fn preserve_snapshot() {
    assert!(nested(7, 8, 9) == (7, 9, 42));
    assert!(parse(-1, 3, 256) == Some(3));
    assert!(parse(7, 256, 8).is_none());
    assert!(parse(7, -1, 8).is_none());
}

#[test]
fn consumed_length_on_failure() {
    let mut invalid: Span<felt252> = array![0x100000000, 7, 8].span();
    assert!(failure(ref invalid).is_none());
    assert!(invalid == array![7, 8].span());
    let mut huge: Span<felt252> = array![0xffffffff, 7, 8].span();
    assert!(failure(ref huge).is_none());
    assert!(huge == array![7, 8].span());
    let mut truncated: Span<felt252> = array![3, 7, 8].span();
    assert!(failure(ref truncated).is_none());
    assert!(truncated == array![7, 8].span());
}

#[test]
fn returned_span() {
    let mut data = array![2, 7, 8, 9].span();
    let output: Span<felt252> = Serde::deserialize(ref data).unwrap();
    assert!(output == array![7, 8].span());
    assert!(data == array![9].span());
}

#[test]
fn short_external() {
    assert!(other(array![8].span(), array![2, 3].span()) == array![2].span());
    assert!(mixed(array![8, 9, 10].span(), 1, 2, true) == array![9, 10].span());
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn wrong_snapshot() {
    other(array![8, 9].span(), array![2].span());
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn wrong_window() {
    mixed(array![8, 9, 10].span(), 1, 2, false);
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn end_wrap() {
    array![1, 2, 3].span().slice(0xffffffff, 2);
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn past_end() {
    width(array![1, 2, 3].span(), 4, 0);
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn hidden_suffix() {
    array![1, 2, 3, 4].span().slice(0, 1).slice(0, 2);
}

#[inline(never)]
fn effect(x: u32) -> u32 {
    assert(x != 0, 'called');
    x
}

#[test]
#[should_panic(expected: ('called',))]
fn hidden_effect() {
    let mut data = array![effect(0), 4, 5].span().slice(1, 1);
    assert!(*data.pop_front().unwrap() == 4);
}
