use core::num::traits::{WideMul, one::One};

fn proportional(x: u128, y: u128, d: u128) -> Option<u128> {
    (x.wide_mul(y) / d.into()).try_into()
}

#[inline(never)]
fn basic(x: u128, d: u128) -> Option<u128> {
    proportional(x, 7500000000, d)
}

#[inline(never)]
fn both(x: u128, d: u128, z: u128, e: u128) -> u128 {
    let primary = proportional(x, 7500000000, d).expect('primary overflow');
    let other = if e == 0 { 0 } else {
        proportional(z, 2500000000, e).expect('secondary overflow')
    };
    primary + other
}

#[test]
fn two_domains() {
    let n: u128 = 0x10000000000000000;
    assert!(both(7, 10, n / 4, n) == 5875000000);
    assert!(both(n, n, 1, 10) == 7750000000);
    assert!(both(n, n, 1, 0) == 7500000000);
}

#[test]
#[should_panic(expected: ('primary overflow',))]
fn first_failure() {
    both(0xffffffffffffffffffffffffffffffff, 1, 0xffffffffffffffffffffffffffffffff, 1);
}

#[test]
#[should_panic(expected: ('secondary overflow',))]
fn last_failure() {
    both(0, 1, 0xffffffffffffffffffffffffffffffff, 1);
}

#[test]
#[should_panic(expected: ('Division by 0',))]
fn zero_denominator() {
    let _ = basic(0xffffffffffffffffffffffffffffffff, 0);
}

#[test]
#[should_panic(expected: ('Division by 0',))]
fn both_zero() {
    let _ = basic(0, 0);
}

fn custom(x: u128, y: u128, d: u128) -> Option<u128> {
    assert(d != 0, 'custom failure');
    (x.wide_mul(y) / d.into()).try_into()
}

#[inline(never)]
fn guarded(x: u128, y: u32, d: u128) -> Option<u128> {
    custom(x, y.into(), d)
}

#[test]
#[should_panic(expected: ('custom failure',))]
fn different_guard() { let _ = guarded(4, 10, 0); }

fn ceiling(n: u256, d: u256) -> u256 { (n + d - One::one()) / d }

fn rounded(x: u128, y: u128, d: u128) -> Option<u128> {
    ceiling(x.wide_mul(y), d.into()).try_into()
}

#[inline(never)]
fn adjusted(x: u128, d: u128) -> Option<u128> { rounded(x, 13, d) }

#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn first_ceil_failure() { let _ = adjusted(0, 0); }

#[test]
#[should_panic(expected: ('Division by 0',))]
fn second_ceil_failure() { let _ = adjusted(2, 0); }

#[test]
fn preserve_ceil() { assert!(adjusted(5, 2) == Some(33)); }

#[inline(never)]
fn opaque(x: u128, y: u128, d: u128) -> Option<u128> { proportional(x, y, d) }

#[test]
fn remain_wide() {
    assert!(opaque(1, 2, 1) == Some(2));
    assert!(opaque(0xffffffffffffffffffffffffffffffff, 0x10000000000000000, 1) == None);
}

#[inline(never)]
fn constrained(x: u64, y: u64, d: u128) -> Option<u128> {
    proportional(x.into(), y.into(), d)
}

#[test]
fn remain_small() { assert!(constrained(6, 11, 5) == Some(13)); }

#[inline(never)]
fn swapped(x: u128, y: u8, d: u128) -> Option<u128> { proportional(y.into(), x, d) }

#[test]
fn reverse_weight() {
    assert!(swapped(7, 5, 3) == Some(11));
    assert!(swapped(0xffffffffffffffffffffffffffffffff, 255, 1) == None);
}

#[inline(never)]
fn same(x: u128) -> Option<u128> { proportional(x, 5, x) }

#[test]
fn repeated_operand() {
    assert!(same(7) == Some(5));
    assert!(same(0xffffffffffffffffffffffffffffffff) == Some(5));
}

#[inline(never)]
fn observed(x: u128, y: u32, d: u128, ref events: Array<u128>) -> bool {
    events.append(d);
    if let Some(share) = proportional(x, y.into(), d) {
        events.append(share);
        true
    } else { false }
}

#[test]
fn effects() {
    let mut events = array![];
    assert!(observed(5, 11, 2, ref events));
    assert!(!observed(0xffffffffffffffffffffffffffffffff, 5, 3, ref events));
    assert!(events == array![2, 27, 3]);
}
