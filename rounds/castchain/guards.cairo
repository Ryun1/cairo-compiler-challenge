#[inline(never)]
fn expose(x: felt252) -> Option<(u8, u16, u32, u64)> {
    let wide: u64 = x.try_into()?;
    let mid: u32 = wide.try_into()?;
    let low: u16 = mid.try_into()?;
    let small: u8 = low.try_into()?;
    Some((small, low, mid, wide))
}

#[test]
fn fields() {
    assert!(expose(255) == Some((255, 255, 255, 255)));
    assert!(expose(256).is_none());
    assert!(expose(0x10000000000000000).is_none());
}

#[inline(never)]
fn classify(x: felt252) -> Result<u8, felt252> {
    let Some::<u64>(word) = x.try_into() else { return Err('word'); };
    let Some::<u8>(byte) = word.try_into() else { return Err('byte'); };
    Ok(byte)
}

#[test]
fn first_failure() {
    assert!(classify(-1) == Err('word'));
    assert!(classify(256) == Err('byte'));
    assert!(classify(0) == Ok(0));
}

#[inline(never)]
fn observed(x: felt252, ref log: Array<u64>) -> Option<u8> {
    let wide: u64 = x.try_into()?;
    log.append(wide);
    wide.try_into()
}

#[test]
fn logging() {
    let mut log = array![];
    assert!(observed(-1, ref log).is_none());
    assert!(observed(256, ref log).is_none());
    assert!(observed(1, ref log) == Some(1));
    assert!(log == array![256, 1]);
}

#[inline(never)]
fn previous(x: felt252) -> Result<u8, u64> {
    let Some::<u64>(word) = x.try_into() else { return Err(0); };
    let Some::<u8>(byte) = word.try_into() else { return Err(word); };
    Ok(byte)
}

#[test]
fn partial() {
    assert!(previous(500) == Err(500));
    assert!(previous(-1) == Err(0));
}

#[inline(never)]
fn exact(x: felt252) -> u8 {
    let word: u64 = x.try_into().expect('invalid word');
    word.try_into().expect('invalid byte')
}

#[test]
#[should_panic(expected: ('invalid word',))]
fn invalid_word() {
    let _ = exact(-1);
}

#[test]
#[should_panic(expected: ('invalid byte',))]
fn invalid_byte() {
    let _ = exact(256);
}

#[inline(never)]
fn pair(x: u128, y: u128) -> Option<(u8, u16)> {
    let wide: u64 = x.try_into()?;
    let narrow: u8 = wide.try_into()?;
    let other: u32 = y.try_into()?;
    let half: u16 = other.try_into()?;
    Some((narrow, half))
}

#[test]
fn independent() {
    assert!(pair(1, 42) == Some((1, 42)));
    assert!(pair(1, 65536).is_none());
    assert!(pair(256, 1).is_none());
}

#[inline(never)]
fn split(x: felt252) -> Result<u8, u128> {
    match core::integer::u128s_from_felt252(x) {
        core::integer::U128sFromFelt252Result::Narrow(word) => {
            let Some::<u8>(byte) = word.try_into() else { return Err(word); };
            Ok(byte)
        },
        core::integer::U128sFromFelt252Result::Wide((high, _)) => Err(high),
    }
}

#[test]
fn high_limb() {
    assert!(split(0x100000000000000000000000000000001) == Err(1));
    assert!(split(256) == Err(256));
    assert!(split(9) == Ok(9));
}

#[inline(never)]
fn unrelated(x: u128, y: u64) -> Option<u8> {
    let _: u32 = x.try_into()?;
    y.try_into()
}

#[test]
fn unrelated_input() {
    assert!(unrelated(0x100000000, 1).is_none());
    assert!(unrelated(42, 1) == Some(1));
}

#[inline(never)]
fn signed_pair(x: i128) -> Option<(i16, i64)> {
    let v: i64 = x.try_into()?;
    let small: i16 = v.try_into()?;
    Some((small, v))
}

#[test]
fn negative() {
    assert!(signed_pair(-1) == Some((-1, -1)));
    assert!(signed_pair(-32768) == Some((-32768, -32768)));
    assert!(signed_pair(-32769).is_none());
}

#[inline(never)]
fn guarded(x: u32) -> Option<u8> {
    if x >= 200 { return None; }
    x.try_into()
}

#[test]
fn below_type_max() {
    assert!(guarded(199) == Some(199));
    assert!(guarded(200).is_none());
}

#[inline(never)]
fn modified(x: u128) -> Option<u8> {
    let word: u64 = x.try_into()?;
    let masked = word % 256;
    masked.try_into()
}

#[test]
fn arithmetic() {
    assert!(modified(257) == Some(1));
}
