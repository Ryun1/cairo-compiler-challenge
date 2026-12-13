#[inline(never)]
REV

#[test]
fn different_order() {
    assert!(reverse(array![4, 5, 6, 7, 8, 9, 10, 11].span()) == 60);
}

#[inline(never)]
fn indexed_until(mut i: u32, amount: u16, stop: u32) -> u64 {
    let mut total = 0_u64;
    while i != stop {
        let addend: u64 = amount.into();
        total += addend;
        i += 1;
    };
    total
}

#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn overflow_first() { indexed_until(0xffffffff, 65535, 0); }
#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn overflow_later() { indexed_until(0xfffffffa, 65535, 0); }
#[test]
fn end_at_limit() {
    assert!(indexed_until(0xfffffffa, 65535, 0xffffffff) == 327675);
}

#[inline(never)]
fn indexed_partial(mut i: u32, xs: Span<u16>, stop: u32) -> (u64, u32) {
    let mut total = 0_u64;
    while i < xs.len() {
        if i == stop { break; };
        let amount: u64 = (*xs.at(i)).into();
        total += amount;
        i += 1;
    };
    (total, i)
}

#[test]
fn break_early() {
    assert!(indexed_partial(1, array![6, 7, 8, 9, 10].span(), 3) == (15, 3));
}
#[test]
fn break_empty() {
    assert!(indexed_partial(1, array![6, 7, 8, 9, 10].span(), 1) == (0, 1));
}

#[inline(never)]
fn indexed_payout(xs: Span<u32>, ref ledger: Array<u32>, stop: u32) -> (u64, u32) {
    let mut i = 0;
    let mut total = 0_u64;
    while i < xs.len() {
        let amount = *xs.at(i);
        assert(i != stop, 'audit failed');
        ledger.append(amount);
        total += amount.into();
        i += 1;
    };
    (total, i)
}

#[test]
fn ordered_updates() {
    let mut ledger = array![];
    let xs = array![3, 8, 13, 18, 23, 28, 33, 38];
    assert!(indexed_payout(xs.span(), ref ledger, 8) == (164, 8));
    assert!(ledger == xs);
}
#[test]
#[should_panic(expected: ('audit failed',))]
fn failed_update() {
    let mut ledger = array![];
    indexed_payout(array![6, 7, 8, 9, 10].span(), ref ledger, 3);
}
#[inline(never)]
fn indirect(xs: Span<u16>, init: u64) -> u64 {
    let mut i = 0;
    let mut total = init;
    while i < xs.len() {
        total += (*xs.at(i)).into();
        i += 1;
    };
    total
}
#[test]
#[should_panic(expected: ('u64_add Overflow',))]
fn overflow_second() {
    indirect(array![1, 2, 3].span(), 0xfffffffffffffffe);
}
#[inline(never)]
fn descending(xs: Span<u32>) -> u64 {
    let mut i = xs.len();
    let mut total = 0_u64;
    while i > 0 {
        i -= 1;
        total += (*xs.at(i)).into();
    };
    total
}
#[test]
fn decrement() {
    assert!(descending(array![10, 20, 30, 40, 50].span()) == 150);
}
