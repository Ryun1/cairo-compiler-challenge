#[inline(never)]
fn distinct(mut packet: Span<felt252>) -> Result<Span<felt252>, u8> {
    let Some(data): Option<Span<felt252>> = Serde::deserialize(ref packet) else {
        return Err(7);
    };
    if packet.is_empty() { Ok(data) } else { Err(9) }
}

#[inline(never)]
fn inspect(ref packet: Span<felt252>) -> Option<Span<felt252>> {
    let data: Span<felt252> = Serde::deserialize(ref packet)?;
    if packet.is_empty() { Some(data) } else { None }
}

#[inline(never)]
fn exact(mut packet: Span<felt252>) -> Option<Span<felt252>> {
    let data: Span<felt252> = Serde::deserialize(ref packet)?;
    if packet.is_empty() { Some(data) } else { None }
}

#[inline(never)]
fn trap(mut packet: Span<felt252>) -> Span<felt252> {
    let data: Span<felt252> = Serde::deserialize(ref packet).expect('malformed');
    assert(packet.is_empty(), 'unexpected trailer');
    data
}

#[inline(never)]
fn keep_last(mut packet: Span<felt252>) -> Option<felt252> {
    let _: Span<felt252> = Serde::deserialize(ref packet)?;
    Some(*packet.pop_back()?)
}

#[inline(never)]
fn repeat(mut packet: Span<felt252>) -> Option<(Span<felt252>, Span<felt252>)> {
    let first: Span<felt252> = Serde::deserialize(ref packet)?;
    let second: Span<felt252> = Serde::deserialize(ref packet)?;
    if packet.is_empty() { Some((first, second)) } else { None }
}

#[inline(never)]
fn tick(ref seen: u32, k: u32) {
    seen += k;
}

#[inline(never)]
fn observed(mut packet: Span<felt252>, ref seen: u32) -> Option<Span<felt252>> {
    let Some(data): Option<Span<felt252>> = Serde::deserialize(ref packet) else {
        tick(ref seen, 1);
        return None;
    };
    if !packet.is_empty() {
        tick(ref seen, 10);
        return None;
    }
    Some(data)
}

#[test]
fn empty() {
    let mut packet = array![].span();
    assert!(exact(packet).is_none());
    assert!(distinct(packet) == Err(7));
    assert!(inspect(ref packet).is_none());
    assert!(packet.is_empty());
    assert!(keep_last(packet).is_none());
}

#[test]
fn empty_packet() {
    let mut packet = array![0].span();
    assert!(exact(packet).unwrap().is_empty());
    assert!(distinct(packet).unwrap().is_empty());
    assert!(inspect(ref packet).unwrap().is_empty());
    assert!(packet.is_empty());
}

#[test]
fn trailing_zero() {
    let mut packet = array![1, 7, 0].span();
    assert!(exact(packet).is_none());
    assert!(distinct(packet) == Err(9));
    assert!(keep_last(packet) == Some(0));
    assert!(inspect(ref packet).is_none());
    assert!(packet == array![0].span());
}

#[test]
fn nested_pair() {
    let packet = array![2, 7, 8, 1, -1].span();
    assert!(repeat(packet) == Some((array![7, 8].span(), array![-1].span())));
    assert!(repeat(array![0, 0].span()).unwrap() == (array![].span(), array![].span()));
    assert!(repeat(array![0, 0, 0].span()).is_none());
    assert!(repeat(array![2, 7, 8, 2, -1].span()).is_none());
}

#[test]
fn effect() {
    let mut seen = 0;
    assert!(observed(array![1, 5].span(), ref seen) == Some(array![5].span()));
    assert!(seen == 0);
    assert!(observed(array![3, 5].span(), ref seen).is_none());
    assert!(seen == 1);
    assert!(observed(array![0, 5].span(), ref seen).is_none());
    assert!(seen == 11);
}

#[test]
#[should_panic(expected: ('malformed',))]
fn short_trap() {
    trap(array![3, 1].span());
}

#[test]
#[should_panic(expected: ('malformed',))]
fn huge_trap() {
    trap(array![0x100000001, 1].span());
}

#[test]
#[should_panic(expected: ('unexpected trailer',))]
fn extra_trap() {
    trap(array![1, 1, 2].span());
}
