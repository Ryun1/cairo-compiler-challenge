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
fn priced(x: u128, y: u16) -> Option<u128> {
    floor_ratio(y.into(), x, 10000)
}

#[test]
fn reversed() { assert!(priced(101, 5000) == Some(50)); }

#[inline(never)]
fn fixed(x: u128) -> Option<u128> { floor_ratio(x, 25, 100) }

#[test]
fn fixed_scale() {
    assert!(fixed(511) == Some(127));
    assert!(fixed(0xffffffffffffffffffffffffffffffff) == Some(0x3fffffffffffffffffffffffffffffff));
}

#[inline(never)]
fn pair(x: u128, y: u16) -> (Option<u128>, Option<u128>) {
    let q = floor_ratio(x, y.into(), 10000);
    let r = ceil_ratio(x, y.into(), 10000);
    (q, r)
}

#[test]
fn two_sites() {
    assert!(pair(1, 5000) == (Some(0), Some(1)));
    assert!(pair(0xffffffffffffffffffffffffffffffff, 65535) == (None, None));
}

#[inline(never)]
fn opaque(x: u128, y: u128) -> Option<u128> { floor_ratio(x, y, 10000) }

#[test]
fn full_product() {
    assert!(opaque(0xffffffffffffffffffffffffffffffff, 0xffffffffffffffffffffffffffffffff) == None);
}

#[inline(never)]
fn runtime(x: u128, y: u16, d: u128) -> Option<u128> { floor_ratio(x, y.into(), d) }

#[test]
#[should_panic(expected: ('Division by 0',))]
fn zero_divisor() { let _ = runtime(10, 4, 0); }

#[inline(never)]
fn zero(x: u128, y: u16) -> Option<u128> { ceil_ratio(x, y.into(), 0) }

#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn zero_rounding_first() { let _ = zero(0, 10); }

#[test]
#[should_panic(expected: ('Division by 0',))]
fn zero_rounding_last() { let _ = zero(1, 10); }

fn altered(x: u128, y: u128, d: u128) -> Option<u128> {
    assert(y < 100, 'invalid price');
    (x.wide_mul(y) / d.into()).try_into()
}

#[inline(never)]
fn limited(x: u128, y: u16) -> Option<u128> { altered(x, y.into(), 100) }

#[test]
#[should_panic(expected: ('invalid price',))]
fn custom_guard() { let _ = limited(10, 100); }

fn forged(x: u256, d: u256) -> u256 { (x + d - 2) / d }

fn adjusted(x: u128, y: u128, d: u128) -> Option<u128> {
    forged(x.wide_mul(y), d.into()).try_into()
}

#[inline(never)]
fn modified(x: u128, y: u16) -> Option<u128> { adjusted(x, y.into(), 100) }

#[test]
fn preserve_alternative() { assert!(modified(1, 1) == Some(0)); }

#[inline(never)]
fn fail_first(x: u128, y: u16, valid: bool) -> u128 {
    assert(valid, 'invalid invoice');
    floor_ratio(x, y.into(), 100).expect('amount too large')
}

#[test]
#[should_panic(expected: ('invalid invoice',))]
fn previous_failure() { fail_first(0xffffffffffffffffffffffffffffffff, 65535, false); }

#[test]
#[should_panic(expected: ('amount too large',))]
fn narrow_failure() { fail_first(0xffffffffffffffffffffffffffffffff, 65535, true); }

#[inline(never)]
fn observed(x: u128, y: u16, ref log: Array<u128>) {
    log.append(1);
    if let Some(price) = ceil_ratio(x, y.into(), 100) {
        log.append(price);
    }
    log.append(2);
}

#[test]
fn observe_order() {
    let mut log = array![];
    observed(101, 50, ref log);
    observed(0xffffffffffffffffffffffffffffffff, 65535, ref log);
    assert!(log == array![1, 51, 2, 1, 2]);
}
