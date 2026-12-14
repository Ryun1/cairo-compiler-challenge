// A failed projection must leave the original cursor and any effects intact.
#[inline(never)]
fn select(ref s: Span<u32>) -> Option<(u32, u32)> {
    let x = *s.get(3)?.unbox();
    let y = *s.get(1)?.unbox();
    s = s.slice(4, s.len() - 4);
    Some((x, y))
}

#[test]
fn aliases() {
    let mut input = array![10, 11, 12, 13, 14, 15, 16, 17];
    let prior = input.span();
    let mut s = prior.slice(1, 5);
    input.append(18);
    assert!(select(ref s) == Some((14, 12)));
    assert!(s == array![15].span());
    assert!(select(ref s).is_none());
    assert!(s == array![15].span());
    assert!(prior.len() == 8 && input.len() == 9);
}

#[inline(never)]
fn parse(mut s: Span<u64>, ref log: Array<u64>) -> Option<(u64, u64, Span<u64>)> {
    let x = *s.get(1)?.unbox();
    log.append(x);
    let y = *s.get(3)?.unbox();
    s = s.slice(4, s.len() - 4);
    Some((x, y, s))
}

#[test]
fn intervening_effect() {
    let mut log = array![];
    assert!(parse(array![5, 6, 7].span(), ref log).is_none());
    assert!(log == array![6]);
}

#[inline(never)]
fn conflict(data: Span<u64>) -> (u64, u64, Span<u64>) {
    let x = *data.get(1).expect('owner missing').unbox();
    let y = *data.get(3).expect('fee missing').unbox();
    (x, y, data.slice(4, data.len() - 4))
}

#[test]
#[should_panic(expected: ('owner missing',))]
fn owner() {
    let _ = conflict(array![0].span());
}

#[test]
#[should_panic(expected: ('fee missing',))]
fn fee() {
    let _ = conflict(array![0, 1, 2].span());
}

#[inline(never)]
fn spend4(s: Span<felt252>, other: Span<felt252>) -> (felt252, Span<felt252>) {
    (*s.at(3), other.slice(4, other.len() - 4))
}

#[test]
fn mixed() {
    let (x, t) = spend4(array![0, 1, 2, 3].span(), array![4, 5, 6, 7, 8].span());
    assert!(x == 3 && t == array![8].span());
}

#[test]
#[should_panic(expected: ('u32_sub Overflow',))]
fn mixed_short() {
    let _ = spend4(array![0, 1, 2, 3].span(), array![4, 5].span());
}

#[inline(never)]
fn shifted(s: Span<u32>) -> (u32, Span<u32>) {
    (*s.at(3), s.slice(5, s.len() - 4))
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn shifted_start() {
    let _ = shifted(array![1, 2, 3, 4, 5].span());
}

#[inline(never)]
fn overlap(s: Span<u32>) -> (u32, Span<u32>) {
    (*s.at(3), s.slice(2, s.len() - 2))
}

#[test]
fn shared_rows() {
    let (x, tail) = overlap(array![1, 2, 3, 4, 5].span());
    assert!(x == 4 && tail == array![3, 4, 5].span());
}

#[inline(never)]
fn extra(s: Span<u32>) -> (u32, Span<u32>) {
    (*s.at(3), s.slice(6, s.len() - 6))
}

#[test]
#[should_panic(expected: ('u32_sub Overflow',))]
fn large_cut() {
    let _ = extra(array![1, 2, 3, 4, 5].span());
}

#[inline(never)]
fn strip(s: Span<u32>) -> (u32, Span<u32>) {
    (*s.at(3), s.slice(4, s.len() - 6))
}

#[test]
fn hidden_tail() {
    let (x, remaining) = strip(array![1, 2, 3, 4, 5, 6, 7].span());
    assert!(x == 4 && remaining == array![5].span());
}

#[inline(never)]
fn read_dynamic(s: Span<u16>, n: u32) -> (u16, Span<u16>) {
    (*s.at(n), s.slice(4, s.len() - 4))
}

#[test]
fn variable() {
    let (x, remaining) = read_dynamic(array![10, 20, 30, 40, 50].span(), 2);
    assert!(x == 30 && remaining == array![50].span());
}

#[inline(never)]
fn mismatch(data: Span<u32>, other: Span<u32>) -> (u32, Span<u32>) {
    (*data.at(3), data.slice(4, other.len() - 4))
}

#[test]
fn other_length() {
    let (x, remaining) = mismatch(array![1, 2, 3, 4, 5, 6].span(), array![11, 12, 13, 14, 15].span());
    assert!(x == 4 && remaining == array![5].span());
}
