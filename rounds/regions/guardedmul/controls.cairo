use core::integer::{u512, u512_safe_div_rem_by_u256};
use core::num::traits::WideMul;

#[inline(never)]
fn full(x: u256, y: u256, d: u256) -> (u512, u256) {
    let denominator = d.try_into().expect('zero');
    u512_safe_div_rem_by_u256(x.wide_mul(y), denominator)
}

#[inline(never)]
fn square(x: u256, d: NonZero<u256>) -> (u512, u256) {
    u512_safe_div_rem_by_u256(x.wide_mul(x), d)
}

#[inline(never)]
fn reused(x: u256, y: u256, d: NonZero<u256>) -> (u512, u256, u128) {
    let p = x.wide_mul(y);
    let (q, r) = u512_safe_div_rem_by_u256(p, d);
    (q, r, p.limb0)
}

#[inline(never)]
fn effect(x: u256, y: u256, d: NonZero<u256>) -> (u512, u256, u256) {
    let p = x.wide_mul(y);
    let sum = x + y;
    let (q, r) = u512_safe_div_rem_by_u256(p, d);
    (q, r, sum)
}

#[inline(never)]
fn wide_mul(x: u256, y: u256) -> u512 { x.wide_mul(y + 1) }

#[inline(never)]
fn user(x: u256, y: u256, d: NonZero<u256>) -> (u512, u256) {
    u512_safe_div_rem_by_u256(wide_mul(x, y), d)
}

#[test]
fn reused_product() {
    let (q, r, p) = reused(7, 8, 11);
    assert!(q.limb0 == 5 && r == 1 && p == 56);
}

#[test]
fn user_function() {
    let (q, r) = user(7, 8, 11);
    assert!(q.limb0 == 5 && r == 8);
}

#[test]
#[should_panic(expected: ('u256_add Overflow',))]
fn first_effect() {
    let m = 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff;
    let _ = effect(m, 1, 2);
}

#[test]
fn keep_order() {
    let (q, r, z) = effect(7, 8, 11);
    assert!(q.limb0 == 5 && r == 1 && z == 15);
}

#[test]
#[should_panic(expected: ('zero',))]
fn zero_small() {
    let _ = full(0, 1, 0);
}

#[test]
#[should_panic(expected: ('zero',))]
fn zero_large() {
    let m = 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff;
    let _ = full(m, m, 0);
}

#[test]
fn low_alias() {
    let (q, r) = square(7, 11);
    assert!(q.limb0 == 4 && r == 5);
}

#[test]
fn high_alias() {
    let (q, r) = square(0x100000000000000000000000000000000, 1);
    assert!(q.limb0 == 0 && q.limb1 == 0 && q.limb2 == 1 && q.limb3 == 0 && r == 0);
}
