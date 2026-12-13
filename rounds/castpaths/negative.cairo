// A join does not preserve a fact from just one incoming edge.
#[inline(never)]
fn merge(enabled: bool, raw: felt252) -> Option<i64> {
    if enabled {
        let _: u8 = raw.try_into()?;
    }
    raw.try_into()
}

#[test]
fn join() {
    assert!(merge(false, -1) == Some(-1));
    assert!(merge(false, 9223372036854775808) == None);
    assert!(merge(true, 256) == None);
    assert!(merge(true, 255) == Some(255));
}

// Two simultaneous witnesses must never be exchanged.
#[inline(never)]
fn others(x: felt252, y: felt252) -> Option<(u16, i32)> {
    let a: u16 = x.try_into()?;
    let b: i32 = y.try_into()?;
    Some((a, b))
}

#[test]
fn disjoint() {
    assert!(others(21, -1) == Some((21, -1)));
    assert!(others(1, 2147483648) == None);
    assert!(others(-1, 1) == None);
}

#[inline(never)]
fn changed(x: felt252) -> Option<u16> {
    let _: u8 = x.try_into()?;
    let raw = x - 16;
    raw.try_into()
}

#[test]
fn changed_field() {
    assert!(changed(15) == None);
    assert!(changed(16) == Some(0));
    assert!(changed(255) == Some(239));
    assert!(changed(256) == None);
}

// A failed unsigned conversion says nothing about negative signed values.
#[inline(never)]
fn signed_after_unsigned(x: felt252) -> Option<i8> {
    if let Some(_) = TryInto::<felt252, u128>::try_into(x) {
        return None;
    }
    x.try_into()
}

#[test]
fn failures() {
    assert!(signed_after_unsigned(-1) == Some(-1));
    assert!(signed_after_unsigned(-128) == Some(-128));
    assert!(signed_after_unsigned(-129) == None);
    assert!(signed_after_unsigned(0) == None);
}

// A negative field element still needs both high and low outputs.
#[inline(never)]
fn split(x: i64) -> u256 {
    let f: felt252 = x.into();
    f.into()
}

#[test]
fn limbs() {
    let n = split(-1);
    assert!(n.high == 10633823966279327296825105735305134080);
    assert!(n.low == 0);
    assert!(split(9) == 9);
}

#[derive(Copy, Drop)]
struct Wrapped {
    payload: u8,
}

impl Twisted of TryInto<felt252, Wrapped> {
    fn try_into(self: felt252) -> Option<Wrapped> {
        if self == 4 { return None; }
        Some(Wrapped { payload: (self + 1).try_into()? })
    }
}

#[inline(never)]
fn custom(x: felt252) -> Option<u8> {
    let _: u8 = x.try_into()?;
    let wrapped: Wrapped = x.try_into()?;
    Some(wrapped.payload)
}

#[test]
fn user_impl() {
    assert!(custom(4) == None);
    assert!(custom(3) == Some(4));
    assert!(custom(255) == None);
}
