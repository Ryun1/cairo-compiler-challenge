use core::num::traits::{WideMul, one::One};

fn floor_ratio(x: u128, y: u128, d: u128) -> Option<u128> {
    (x.wide_mul(y) / d.into()).try_into()
}

fn ceiling(x: u256, d: u256) -> u256 {
    (x + d - One::one()) / d
}

fn ceil_ratio(x: u128, y: u128, d: u128) -> Option<u128> {
    ceiling(x.wide_mul(y), d.into()).try_into()
}

#[inline(never)]
fn unknown(x: u128, y: u128, d: u128) -> Option<u128> {
    (x.wide_mul(y) / d.into()).try_into()
}

#[test]
fn dynamic() {
    let max = 0xffffffffffffffffffffffffffffffff;
    assert!(unknown(max, max, max) == Some(max));
}

#[inline(never)]
fn two_word(x: u128, y: u128) -> Option<u128> {
    (x.wide_mul(y) / 0x100000000000000000000000000000000).try_into()
}

#[test]
fn reject_high() {
    let max = 0xffffffffffffffffffffffffffffffff;
    assert!(two_word(max, max) == Some(max - 1));
}

#[inline(never)]
fn zero(x: u128, y: u128) -> Option<u128> {
    (x.wide_mul(y) / 0).try_into()
}

#[test]
#[should_panic(expected: ('Division by 0',))]
fn reject_zero() { let _ = zero(0, 4); }

#[inline(never)]
fn shared(x: u128, y: u128) -> (Option<u128>, u128) {
    let p = x.wide_mul(y);
    ((p / 1000000000000000000).try_into(), p.low)
}

#[test]
fn keep_product() {
    let max = 0xffffffffffffffffffffffffffffffff;
    assert!(shared(max, max) == (None, 1));
}

#[inline(never)]
fn ceil_full(x: u128, y: u128) -> Option<u128> {
    ceil_ratio(x, y, 1000000000000000000)
}

#[test]
fn reject_full_ceiling() {
    let max = 0xffffffffffffffffffffffffffffffff;
    assert!(ceil_full(1, 1) == Some(1));
    assert!(ceil_full(max, max) == None);
}

#[inline(never)]
fn chain(x: u128, y: u128, z: u128) -> u128 {
    let n: u128 = (x.wide_mul(y) / 1000000000000000000).try_into().expect('earlier');
    (n.wide_mul(z) / 1000000000000000000000000000).try_into().expect('later')
}

#[test]
#[should_panic(expected: ('earlier',))]
fn first_failure() {
    let max = 0xffffffffffffffffffffffffffffffff;
    chain(max, max, max);
}

#[test]
#[should_panic(expected: ('later',))]
fn later_failure() {
    let max = 0xffffffffffffffffffffffffffffffff;
    chain(max, 1000000000000000000, max);
}

#[test]
fn composite() {
    let max = 0xffffffffffffffffffffffffffffffff;
    assert!(chain(max, 1000000000000000000, 1000000000000000000000000000) == max);
}
