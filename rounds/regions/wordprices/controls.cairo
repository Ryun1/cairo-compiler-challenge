#[inline(never)]
fn shared(x: u128, p: u64, y: u16) -> (u256, u256) {
    let amount: u256 = x.into();
    let cost = amount * p.into();
    (cost, cost + y.into())
}

#[test]
fn shared_export() {
    assert!(shared(20, 40, 3) == (800, 803));
    assert!(shared(0xffffffffffffffffffffffffffffffff, 2, 2) ==
        (u256 {low: 0xfffffffffffffffffffffffffffffffe, high: 1}, u256 {low: 0, high: 2}));
}

#[inline(never)]
fn two(x: u128, p: u64, y: u16) -> (u256, u256) {
    let amount: u256 = x.into();
    (amount * p.into(), amount * y.into())
}

#[test]
fn multiple_roots() { assert!(two(20, 40, 3) == (800, 60)); }

#[inline(never)]
fn dependencies(x: u128, p: u64, y: u16) -> u256 {
    let amount: u256 = x.into();
    let line = amount * p.into();
    (line + line) * y.into()
}

#[test]
fn repeated_charge() { assert!(dependencies(20, 40, 3) == 4800); }

#[inline(never)]
fn scripted(x: u128, p: u64, y: u16, valid: bool, ref log: Array<u32>) -> u256 {
    let amount: u256 = x.into();
    let line = amount * p.into();
    log.append(11);
    assert(valid, 'bad invoice');
    let scaled = line * y.into();
    log.append(12);
    scaled
}

#[test]
fn unrelated_effects() {
    let mut log = array![];
    assert!(scripted(20, 40, 3, true, ref log) == 2400);
    assert!(log == array![11, 12]);
}

#[test]
#[should_panic(expected: ('bad invoice',))]
fn earlier_failure() {
    let mut log = array![];
    scripted(20, 40, 3, false, ref log);
}

#[inline(never)]
fn debit(x: u128, p: u64, balance: u256) -> u256 {
    let amount: u256 = x.into();
    balance - amount * p.into()
}

#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn underfunded() { debit(20, 40, 799); }

#[inline(never)]
fn full(x: u256, p: u256, y: u256, select: bool) -> u256 {
    let cost = x * p;
    assert(select, 'bad key');
    cost * y
}

#[test]
#[should_panic(expected: ('u256_mul Overflow',))]
fn masked_overflow() {
    full(0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff, 2, 0, false);
}

#[test]
#[should_panic(expected: ('bad key',))]
fn unmasked_input() {
    full(0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff, 1, 0, false);
}

#[inline(never)]
fn scaled(x: u128, p: u64, y: u64, z: u8) -> u256 {
    let value: u256 = x.into();
    value * p.into() * y.into() * z.into()
}

#[test]
#[should_panic(expected: ('u256_mul Overflow',))]
fn retained_overflow() {
    scaled(0xffffffffffffffffffffffffffffffff, 0xffffffffffffffff, 0xffffffffffffffff, 2);
}

#[inline(never)]
fn taxed(x: u128, p: u64, surcharge: u256) -> u256 {
    let value: u256 = x.into();
    value * p.into() + surcharge
}

#[test]
#[should_panic(expected: ('u256_add Overflow',))]
fn retained_carry() {
    taxed(1, 1, 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff);
}

#[inline(never)]
fn altered(x: u128) -> u256 { x.into() + 11 }

#[inline(never)]
fn custom(x: u128, p: u64) -> u256 { altered(x) * p.into() }

#[test]
fn custom_conversion() { assert!(custom(1, 2) == 24); }

#[inline(never)]
fn piecewise(x: u128, p: u64, y: u32, scaled: bool) -> u256 {
    let amount: u256 = x.into();
    let price = amount * p.into();
    if scaled { price * y.into() } else { price }
}

#[test]
fn conditional() {
    assert!(piecewise(2, 3, 5, true) == 30);
    assert!(piecewise(2, 3, 5, false) == 6);
}

#[inline(never)]
fn mixed(x: u128, p: u64, y: u8, other: u256) -> u256 {
    let value: u256 = x.into();
    let charge = value * p.into();
    let liability = other - y.into();
    liability + charge
}

#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn independent_failure() { mixed(100, 10, 2, 1); }

#[test]
fn independent_success() { assert!(mixed(100, 10, 2, 3) == 1001); }
