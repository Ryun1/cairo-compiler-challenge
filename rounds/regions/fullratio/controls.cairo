use core::num::traits::WideMul;

#[inline(never)]
fn logged(x: u128, y: u128, d: u128, ref seen: Array<u128>) -> Option<u128> {
    let p = x.wide_mul(y);
    seen.append(y);
    let q: Option<u128> = (p / d.into()).try_into();
    if let Some(t) = q {
        seen.append(t);
    }
    q
}

#[test]
fn keep_effects() {
    let max = 0xffffffffffffffffffffffffffffffff;
    let mut events = array![];
    assert!(logged(max, max, max, ref events) == Some(max));
    assert!(logged(max, 2, 1, ref events) == None);
    assert!(events == array![max, max, 2]);
}

#[inline(never)]
fn before(x: u128, y: u128, d: u128, success: bool) -> u128 {
    let p = x.wide_mul(y);
    assert(success, 'caller');
    (p / d.into()).try_into().expect('result')
}

#[test]
#[should_panic(expected: ('caller',))]
fn order() {
    before(0xffffffffffffffffffffffffffffffff, 2, 0, false);
}

#[inline(never)]
fn discounts(x: u128, y: u128, d: u128, e: u128) -> u128 {
    let q: u128 = (x.wide_mul(y) / d.into()).try_into().expect('first');
    (q.wide_mul(y) / e.into()).try_into().expect('second')
}

#[test]
#[should_panic(expected: ('first',))]
fn first_overflow() {
    discounts(0xffffffffffffffffffffffffffffffff, 2, 1, 0);
}

#[test]
#[should_panic(expected: ('second',))]
fn later_overflow() {
    let max = 0xffffffffffffffffffffffffffffffff;
    discounts(max, max, max, 1);
}

#[test]
#[should_panic(expected: ('Division by 0',))]
fn later_zero() {
    let max = 0xffffffffffffffffffffffffffffffff;
    discounts(max, max, max, 0);
}

#[test]
fn chain() {
    let max = 0xffffffffffffffffffffffffffffffff;
    assert!(discounts(max, max, max, max) == max);
}

#[inline(never)]
fn reused(x: u128) -> Option<u128> {
    (x.wide_mul(x) / x.into()).try_into()
}

#[test]
fn alias() {
    let max = 0xffffffffffffffffffffffffffffffff;
    assert!(reused(max) == Some(max));
    assert!(reused(1) == Some(1));
    assert!(reused(0x10000000000000000) == Some(0x10000000000000000));
}

#[test]
#[should_panic(expected: ('Division by 0',))]
fn alias_zero() {
    let _ = reused(0);
}

#[inline(never)]
fn wide_result(x: u128, y: u128, d: u128) -> (Option<u128>, u128) {
    let p = x.wide_mul(y);
    let q = p / d.into();
    (q.try_into(), q.high)
}

#[test]
fn shared_quotient() {
    let max = 0xffffffffffffffffffffffffffffffff;
    assert!(wide_result(max, max, 1) == (None, max - 1));
}

#[inline(never)]
fn numerator(x: u128, y: u128, d: u128) -> (Option<u128>, u128) {
    let p = x.wide_mul(y);
    ((p / d.into()).try_into(), p.low)
}

#[test]
fn shared_product() {
    let max = 0xffffffffffffffffffffffffffffffff;
    assert!(numerator(max, max, 1) == (None, 1));
}

#[inline(never)]
fn distinct(x: u128, y: u128, d: u128) -> Option<u128> {
    let p = x.wide_mul(y);
    let denom: u256 = d.into();
    ((p + denom - 1) / denom).try_into()
}

#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn ceiling() {
    let _ = distinct(0, 1, 0);
}
