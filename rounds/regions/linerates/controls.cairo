use core::num::traits::WideMul;

#[inline(never)]
fn logged(x: u128, rate: u16, d: u128, ref events: Array<u128>) -> Option<u128> {
    events.append(rate.into());
    let p = x.wide_mul(rate.into());
    events.append(x);
    let q = p / d.into();
    let value: Option<u128> = q.try_into();
    if let Some(amount) = value {
        events.append(amount);
    }
    value
}

#[test]
fn keep_effects() {
    let max = 0xffffffffffffffffffffffffffffffff;
    let mut events = array![];
    assert!(logged(13, 11, 5, ref events) == Some(28));
    assert!(logged(max, 2, 1, ref events) == None);
    assert!(events == array![11, 13, 28, 2, max]);
}

#[inline(never)]
fn consecutive(x: u128, rate: u16, d: u128, e: u128) -> u128 {
    let q: u128 = (x.wide_mul(rate.into()) / d.into()).try_into().expect('earlier');
    (q.wide_mul(17) / e.into()).try_into().expect('later')
}

#[test]
fn chain() { assert!(consecutive(10, 11, 2, 7) == 133); }

#[test]
#[should_panic(expected: ('Division by 0',))]
fn first_panic() {
    consecutive(0xffffffffffffffffffffffffffffffff, 3, 0, 0);
}

#[test]
#[should_panic(expected: ('earlier',))]
fn before_zero() {
    consecutive(0xffffffffffffffffffffffffffffffff, 3, 1, 0);
}

#[test]
#[should_panic(expected: ('later',))]
fn after_success() {
    consecutive(0xffffffffffffffffffffffffffffffff, 1, 1, 1);
}

#[inline(never)]
fn shared(x: u128, rate: u16, d: u128) -> (Option<u128>, u128) {
    let p = x.wide_mul(rate.into());
    let q = p / d.into();
    (q.try_into(), p.high)
}

#[test]
fn retain_product() {
    assert!(shared(0xffffffffffffffffffffffffffffffff, 2, 1) == (None, 1));
}

#[inline(never)]
fn quotient(x: u128, rate: u16, d: u128) -> (Option<u128>, u128) {
    let q = x.wide_mul(rate.into()) / d.into();
    (q.try_into(), q.high)
}

#[test]
fn retain_quotient() {
    assert!(quotient(0xffffffffffffffffffffffffffffffff, 17, 1) == (None, 16));
}

#[inline(never)]
fn full(x: u128, y: u128, d: u128) -> Option<u128> {
    (x.wide_mul(y) / d.into()).try_into()
}

#[test]
fn unbounded_factor() {
    let max = 0xffffffffffffffffffffffffffffffff;
    assert!(full(max, max, max) == Some(max));
    assert!(full(max, max, 17) == None);
}

#[inline(never)]
fn upper(x: u128, y: u16) -> Option<u128> {
    (x.wide_mul(y.into()) / 0x100000000000000000000000000000000).try_into()
}

#[test]
fn high_denominator() {
    assert!(upper(0xffffffffffffffffffffffffffffffff, 14) == Some(13));
}

#[inline(never)]
fn reverse(x: u128, y: u8, d: u128) -> Option<u128> {
    let rate: u128 = y.into();
    (rate.wide_mul(x) / d.into()).try_into()
}

#[test]
fn reversed_order() { assert!(reverse(13, 11, 5) == Some(28)); }

#[inline(never)]
fn repeated(x: u128) -> Option<u128> {
    (x.wide_mul(4096) / x.into()).try_into()
}

#[test]
fn repeated_input() {
    let max = 0xffffffffffffffffffffffffffffffff;
    assert!(repeated(7) == Some(4096));
    assert!(repeated(max) == Some(4096));
}

#[inline(never)]
fn prior(x: u128, rate: u16, d: u128, ok: bool) -> Option<u128> {
    let p = x.wide_mul(rate.into());
    assert(ok, 'prior');
    (p / d.into()).try_into()
}

#[test]
#[should_panic(expected: ('prior',))]
fn prior_panic() {
    let _ = prior(0xffffffffffffffffffffffffffffffff, 2, 0, false);
}

#[inline(never)]
fn fixed_zero(x: u128, rate: u16) -> Option<u128> {
    (x.wide_mul(rate.into()) / 0).try_into()
}

#[test]
#[should_panic(expected: ('Division by 0',))]
fn fixed_panic() {
    let _ = fixed_zero(12, 7);
}

#[inline(never)]
fn ceiling(x: u128, rate: u16, d: u128) -> Option<u128> {
    let p = x.wide_mul(rate.into());
    let denom: u256 = d.into();
    ((p + denom - 1) / denom).try_into()
}

#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn ceiling_panic() {
    let _ = ceiling(0, 1, 0);
}
