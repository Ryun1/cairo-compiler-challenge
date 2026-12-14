#[inline(never)]
fn checked(mut s: Span<u64>) -> u64 {
    if s.is_empty() { panic_with_felt252('early'); };
    *s.pop_back().expect('late')
}

#[test]
#[should_panic(expected: ('early',))]
fn precedence() {
    let _ = checked(array![10, 11].span().slice(1, 0));
}

#[test]
fn hidden() {
    assert!(checked(array![0, 1, 2, 3, 4].span().slice(1, 3)) == 3);
}

#[inline(never)]
fn opposite(mut a: Span<u64>) -> Option<(u64, u64)> {
    let mut b = a;
    Some((*a.pop_front()?, *b.pop_back()?))
}

#[test]
fn live_result() {
    assert!(opposite(array![1, 2, 3].span()) == Some((1, 3)));
    assert!(opposite(array![].span()).is_none());
}

#[inline(never)]
fn other(a: Span<u64>, b: Span<u64>) -> Option<u64> {
    if a.is_empty() { return None; }
    Some(*b.at(0))
}

#[test]
fn separate() {
    assert!(other(array![0].span(), array![1].span()) == Some(1));
    assert!(other(array![].span(), array![1].span()).is_none());
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn separate_empty() {
    let _ = other(array![1].span(), array![].span());
}

#[inline(never)]
fn twice(ref s: Span<u64>) -> Option<u64> {
    let _ = s.pop_front()?;
    Some(*s.pop_front()?)
}

#[test]
fn advanced() {
    let mut s = array![8].span();
    assert!(twice(ref s).is_none());
    assert!(s.is_empty());
    let mut t = array![9, 10, 11].span();
    assert!(twice(ref t) == Some(10));
    assert!(t == array![11].span());
}

#[inline(never)]
fn probe(s: Span<u64>, ref events: Array<felt252>) -> Option<u64> {
    if s.is_empty() { return None; }
    events.append('read');
    Some(*s.at(0))
}

#[test]
fn observer() {
    let mut log = array![];
    assert!(probe(array![].span(), ref log).is_none());
    assert!(log.is_empty());
    assert!(probe(array![99].span(), ref log) == Some(99));
    assert!(log == array!['read']);
}

#[inline(never)]
fn guarded(ref s: Span<felt252>) -> Option<felt252> {
    if s.is_empty() { return None; }
    if s.is_empty() { return Some(42); }
    if s.is_empty() { return Some(43); }
    Some(*s.pop_front().unwrap())
}

#[test]
fn repeated() {
    let mut s = array![10].span();
    assert!(guarded(ref s) == Some(10));
    assert!(s.is_empty());
    assert!(guarded(ref s).is_none());
}

#[inline(never)]
fn advance(ref s: Span<u64>) -> Option<u64> {
    if s.is_empty() { return None; }
    Some(*s.pop_back().unwrap())
}

#[test]
fn alias() {
    let mut array = array![8, 7, 6, 5];
    let view = array.span();
    let mut selected = view.slice(1, 2);
    array.append(4);
    assert!(advance(ref selected) == Some(6));
    assert!(advance(ref selected) == Some(7));
    assert!(advance(ref selected).is_none());
    assert!(view == array![8, 7, 6, 5].span() && array.len() == 5);
}

#[inline(never)]
fn arbitrary(s: Span<u64>, n: u32) -> Option<u64> {
    if s.is_empty() { return None; }
    Some(*s.at(n))
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn later() {
    let _ = arbitrary(array![3, 4].span(), 2);
}

#[inline(never)]
fn independent(s: Span<u64>) -> Option<u64> {
    if s.is_empty() { return None; }
    let t = s.slice(1, s.len()-1);
    Some(*t.at(0))
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn reset() {
    let _ = independent(array![1].span());
}

#[inline(never)]
fn noncopy(s: Span<Array<felt252>>) -> Option<Span<felt252>> {
    if s.is_empty() { return None; }
    Some(s.at(0).span())
}

#[test]
fn nested() {
    let all = array![array![1, 2], array![3]];
    assert!(noncopy(all.span()) == Some(array![1, 2].span()));
    assert!(*all.at(1).at(0) == 3);
}
