use core::num::traits::{CheckedMul, OverflowingMul, WideMul};

#[inline(never)]
fn overflow(x: u128, n: u16) -> (u128, bool) {
    x.overflowing_mul(n.into())
}

#[inline(never)]
fn check(x: u128, n: u16) -> Option<u128> {
    x.checked_mul(n.into())
}

#[test]
fn checked_and_wrapping() {
    let max = 0xffffffffffffffffffffffffffffffff;
    assert!(check(max, 1) == Some(max));
    assert!(check(max, 2) == None);
    assert!(overflow(max, 1) == (max, false));
    assert!(overflow(max, 2) == (max - 1, true));
    assert!(overflow(max, 65535) == (max - 65534, true));
}

#[inline(never)]
fn split(x: u128, y: u128, n: u32) -> (u256, u256, u256) {
    let a = x.wide_mul(n.into());
    let b = y.wide_mul(10000);
    let c = a.low.wide_mul(n.into());
    (a, b, c)
}

#[test]
fn multiple_live_pairs() {
    let max = 0xffffffffffffffffffffffffffffffff;
    let (a, b, c) = split(max, max, 3);
    assert!(a == u256 { high: 2, low: max - 2 });
    assert!(b == u256 { high: 9999, low: max - 9999 });
    assert!(c == u256 { high: 2, low: max - 8 });
}

#[inline(never)]
fn invoice(x: u128, n: u16, valid: bool, multiplier: u16, approved: bool) -> u128 {
    let amount = x * n.into();
    assert(valid, 'Invalid');
    let final_amount = amount * multiplier.into();
    assert(approved, 'Approval');
    final_amount
}

#[test]
#[should_panic(expected: ('u128_mul Overflow',))]
fn early_overflow() {
    invoice(0xffffffffffffffffffffffffffffffff, 2, false, 0, false);
}

#[test]
#[should_panic(expected: ('Invalid',))]
fn intervening_check() {
    invoice(0xffffffffffffffffffffffffffffffff, 1, false, 2, false);
}

#[test]
#[should_panic(expected: ('u128_mul Overflow',))]
fn late_overflow() {
    invoice(0xffffffffffffffffffffffffffffffff, 1, true, 2, false);
}

#[test]
#[should_panic(expected: ('Approval',))]
fn last_check() {
    invoice(0xffffffffffffffffffffffffffffffff, 0, true, 2, false);
}

#[test]
fn reset() {
    assert!(invoice(0xffffffffffffffffffffffffffffffff, 1, true, 0, true) == 0);
    assert!(invoice(3, 7, true, 11, true) == 231);
}

#[inline(never)]
fn smaller(x: u64, n: u64) -> u128 {
    let amount: u128 = x.into();
    amount * n.into()
}

#[inline(never)]
fn bigger(x: u128, n: u128) -> u256 {
    x.wide_mul(n)
}

#[test]
fn adverse_widths() {
    let max = 0xffffffffffffffffffffffffffffffff;
    assert!(smaller(0xffffffffffffffff, 0xffffffffffffffff) == 0xfffffffffffffffe0000000000000001);
    assert!(bigger(max, max) == u256 { high: max - 1, low: 1 });
}

#[inline(never)]
fn scales(x: u128, n: u16) -> u128 {
    // A non-widening, even though the final addition is itself total.
    let y: u128 = n.into();
    x * (y + 0xffffffffffffffffffffffffffff0000)
}

#[test]
#[should_panic(expected: ('u128_mul Overflow',))]
fn not_a_widening() {
    scales(2, 1);
}

#[inline(never)]
fn choose(x: u128, n: u16, large: u128, small: bool) -> u256 {
    let y = if small { n.into() } else { large };
    x.wide_mul(y)
}

#[test]
fn mixed_join() {
    let max = 0xffffffffffffffffffffffffffffffff;
    assert!(choose(max, 0, max, false) == u256 { high: max - 1, low: 1 });
    assert!(choose(max, 3, max, true) == u256 { high: 2, low: max - 2 });
}
