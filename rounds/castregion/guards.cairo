use core::integer::{u128s_from_felt252, U128sFromFelt252Result};

#[inline(never)]
fn pair(mut raw: Span<felt252>) -> Option<((u8, u32), Span<felt252>)> {
    let (code, time): (u64, u64) = Serde::deserialize(ref raw)?;
    Some(((code.try_into()?, time.try_into()?), raw))
}

#[inline(never)]
fn last(mut raw: Span<felt252>) -> Option<((u8, u32), Span<felt252>)> {
    let code: u64 = (*raw.pop_back()?).try_into()?;
    let time: u64 = (*raw.pop_back()?).try_into()?;
    Some(((code.try_into()?, time.try_into()?), raw))
}

#[inline(never)]
fn live(a: u128, b: u128) -> Option<(u8, u32, u64)> {
    let first: u64 = a.try_into()?;
    let second: u64 = b.try_into()?;
    let x: u8 = first.try_into()?;
    let y: u32 = second.try_into()?;
    Some((x, y, first))
}

#[inline(never)]
fn classify(a: u128, b: u128) -> Result<u8, felt252> {
    let Some::<u64>(first) = a.try_into() else { return Err('first'); };
    let Some::<u64>(_) = b.try_into() else { return Err('second'); };
    let Some::<u8>(x) = first.try_into() else { return Err('first'); };
    Ok(x)
}

#[test]
fn shifted() {
    let data = array![4, 5, 8, 13, 21, 34];
    let (head, tail) = pair(data.span().slice(1, 4)).unwrap();
    assert!(head == (5, 8));
    assert!(tail == array![13, 21].span());
}

#[test]
fn reverse() {
    let data = array![4, 5, 8, 13, 21, 34];
    let (head, tail) = last(data.span().slice(1, 4)).unwrap();
    assert!(head == (21, 13));
    assert!(tail == array![5, 8].span());
    assert!(last(data.span().slice(2, 1)).is_none());
}

#[test]
fn missing() {
    let data = array![4, 255, 8, 13, 21, 34];
    assert!(pair(data.span().slice(1, 1)).is_none());
    assert!(pair(data.span().slice(2, 0)).is_none());
    assert!(pair(array![256, -1].span()).is_none());
    assert!(pair(array![256].span()).is_none());
}

#[test]
fn retained() {
    assert!(live(255, 0xffffffff) == Some((255, 0xffffffff, 255)));
    assert!(live(256, 0).is_none());
    assert!(live(0, 0x100000000).is_none());
    assert!(live(1, 0x10000000000000000).is_none());
}

#[test]
fn priority() {
    assert!(classify(0x10000000000000000, 0x10000000000000000) == Err('first'));
    assert!(classify(256, 0x10000000000000000) == Err('second'));
    assert!(classify(256, 0) == Err('first'));
    assert!(classify(255, 0) == Ok(255));
}

#[inline(never)]
fn cursor(ref raw: Span<felt252>) -> Option<(u8, u16)> {
    let (a, b): (u64, u64) = Serde::deserialize(ref raw)?;
    let x: u8 = a.try_into()?;
    let y: u16 = b.try_into()?;
    Some((x, y))
}

#[test]
fn consumed() {
    let mut early = array![-1, 5, 8].span();
    assert!(cursor(ref early).is_none());
    assert!(early == array![5, 8].span());
    let mut later = array![256, 5, 8].span();
    assert!(cursor(ref later).is_none());
    assert!(later == array![8].span());
    let mut final = array![1, 2, 5].span();
    assert!(cursor(ref final) == Some((1, 2)));
    assert!(final == array![5].span());
}

#[inline(never)]
fn ledger(a: u128, b: u128, ref log: Array<u128>) -> Option<(u8, u64)> {
    let first: u64 = a.try_into()?;
    log.append(b);
    let second: u64 = b.try_into()?;
    Some((first.try_into()?, second))
}

#[test]
fn observed() {
    let mut log = array![];
    assert!(ledger(256, 1, ref log).is_none());
    assert!(ledger(0x10000000000000000, 2, ref log).is_none());
    assert!(ledger(2, 3, ref log) == Some((2, 3)));
    assert!(log == array![1, 3]);
}

#[inline(never)]
fn extract(a: u128, b: u128) -> Option<u8> {
    let key: u64 = a.try_into()?;
    let _check: u64 = b.try_into().expect('bad check');
    key.try_into()
}

#[test]
#[should_panic(expected: ('bad check',))]
fn distinct_panic() {
    let _ = extract(256, 0x10000000000000000);
}

#[test]
fn no_panic() {
    assert!(extract(0x10000000000000000, 0x10000000000000000).is_none());
}

#[inline(never)]
fn flag(a: felt252, b: felt252) -> Result<u8, u128> {
    let Some::<u64>(key) = a.try_into() else { return Err(0); };
    let value = match u128s_from_felt252(b) {
        U128sFromFelt252Result::Narrow(v) => v,
        U128sFromFelt252Result::Wide((high, _)) => { return Err(high); },
    };
    let Some::<u8>(tiny) = key.try_into() else { return Err(0); };
    let _ = value;
    Ok(tiny)
}

#[test]
fn high_limb() {
    assert!(flag(256, 0x200000000000000000000000000000005) == Err(2));
    assert!(flag(256, 5) == Err(0));
    assert!(flag(1, 5) == Ok(1));
}

#[inline(never)]
fn reuse(a: u128, b: u128) -> Option<(u8, u16, u32, u64)> {
    let k: u64 = a.try_into()?;
    let t: u64 = b.try_into()?;
    let i: u32 = k.try_into()?;
    let u: u16 = t.try_into()?;
    let j: u8 = i.try_into()?;
    Some((j, u, i, k))
}

#[test]
fn many() {
    assert!(reuse(255, 65535) == Some((255, 65535, 255, 255)));
    assert!(reuse(256, 0).is_none());
    assert!(reuse(0, 65536).is_none());
}

#[inline(never)]
fn compare(a: u128, b: u128) -> Option<(u8, u8)> {
    let k: u64 = a.try_into()?;
    let t: u64 = b.try_into()?;
    let i: u8 = t.try_into()?;
    let j: u8 = k.try_into()?;
    Some((j, i))
}

#[test]
fn reversed_order() {
    assert!(compare(93, 139) == Some((93, 139)));
    assert!(compare(256, 0).is_none());
    assert!(compare(0, 256).is_none());
}
