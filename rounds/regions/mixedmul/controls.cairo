use core::num::traits::WideMul;

#[inline(never)]
fn check(x: u256, y: u256, a: u128, b: u128, c: u128, d: u128) {
    let z = x.wide_mul(y);
    assert!(z.limb0 == a && z.limb1 == b && z.limb2 == c && z.limb3 == d);
}

#[inline(never)]
fn u256_wide_mul(x: u256, y: u256) -> core::integer::u512 {
    core::integer::u512 { limb0: x.low, limb1: y.high, limb2: x.low, limb3: y.high }
}

#[test]
fn shadow() {
    assert!(u256_wide_mul(7, 2).limb2 == 7);
}

#[inline(never)]
fn small(x: u128, y: u128) -> u256 { x.wide_mul(y) }

#[test]
fn other_type() {
    assert!(small(5, 17) == 85);
}

#[inline(never)]
fn same(x: u256) -> u128 {
    let p = x.wide_mul(x);
    p.limb3 - p.limb2
}

#[test]
fn alias() {
    assert!(same(0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) == 1);
}

#[inline(never)]
fn narrowed(x: u256, y: u256) -> Option<u256> { x.wide_mul(y).try_into() }

#[test]
fn conversion() {
    let x = 0x100000000000000000000000000000000;
    assert!(narrowed(x, x) == None);
    assert!(narrowed(x, 5) == Some(5 * x));
}

#[inline(never)]
fn wrapping(x: u256, y: u256) -> u256 {
    core::num::traits::OverflowingMul::overflowing_mul(x, y).0
}

#[test]
fn wrapped() {
    let x = 0x100000000000000000000000000000000;
    assert!(wrapping(x, x) == 0);
}
