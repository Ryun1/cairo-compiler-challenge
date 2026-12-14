use core::dict::{Felt252Dict, SquashedFelt252DictImpl};

#[inline(never)]
pub fn points(rows: Span<(felt252, felt252)>) -> Array<(felt252, felt252, felt252)> {
    let mut totals: Felt252Dict<felt252> = Default::default();
    for item in rows {
        let (owner, award) = *item;
        let old = totals.get(owner);
        totals.insert(owner, old + award);
    }
    totals.squash().into_entries()
}

#[inline(never)]
pub fn credit(rows: Span<(felt252, u64)>) -> Array<(felt252, u64, u64)> {
    let mut balances: Felt252Dict<u64> = Default::default();
    for item in rows {
        let (owner, amount) = *item;
        let old = balances.get(owner);
        balances.insert(owner, old + amount);
    }
    balances.squash().into_entries()
}

#[inline(never)]
pub fn histogram(input: Span<u32>) -> u32 {
    let mut counts: Felt252Dict<u32> = Default::default();
    let mut pairs = 0_u32;
    for v in input {
        let key: felt252 = (*v % 7).into();
        let previous = counts.get(key);
        counts.insert(key, previous + 1);
        pairs += previous;
    };
    pairs
}

#[inline(never)]
pub fn ledger(rows: Span<(felt252, u64)>) -> Array<(felt252, u64, u64)> {
    let mut balances: Felt252Dict<u64> = Default::default();
    for item in rows {
        let (owner, amount) = *item;
        let old = balances.get(owner);
        balances.insert(owner, old + amount);
        let updated = balances.get(owner);
        assert!(updated >= amount);
    }
    balances.squash().into_entries()
}

fn awards(n: u32, k: u32) -> Array<(felt252, felt252)> {
    let mut entries = array![];
    for i in 0..n {
        let id: felt252 = (i % k).into();
        entries.append((id, 5));
    }
    entries
}

fn payments(n: u32, k: u32) -> Array<(felt252, u64)> {
    let mut entries = array![];
    for i in 0..n {
        let id: felt252 = (i % k).into();
        entries.append((id, 7));
    }
    entries
}

fn verify_points(result: Array<(felt252, felt252, felt252)>, n: u32, k: u32) {
    assert!(result.len() == k);
    for i in 0..k {
        let expected: felt252 = (n / k).into();
        assert!(*result.at(i) == (i.into(), 0, expected * 5));
    }
}

fn verify_credit(result: Array<(felt252, u64, u64)>, n: u32, k: u32) {
    assert!(result.len() == k);
    for i in 0..k {
        let expected: u64 = (n / k).into();
        assert!(*result.at(i) == (i.into(), 0, expected * 7));
    }
}

#[test]
fn empty() {
    verify_points(points(awards(0, 0).span()), 0, 0);
    verify_credit(credit(payments(0, 0).span()), 0, 0);
}

#[test]
fn one() {
    verify_points(points(awards(1, 1).span()), 1, 1);
    verify_credit(credit(payments(1, 1).span()), 1, 1);
}

#[test]
fn unique_points() {
    verify_points(points(awards(128, 128).span()), 128, 128);
}

#[test]
fn unique_credit() {
    verify_credit(credit(payments(128, 128).span()), 128, 128);
}

#[test]
fn repeated_points() {
    verify_points(points(awards(1024, 8).span()), 1024, 8);
}

#[test]
fn repeated_credit() {
    verify_credit(credit(payments(1024, 8).span()), 1024, 8);
}

#[test]
fn mixed_credit() {
    verify_credit(ledger(payments(1024, 64).span()), 1024, 64);
}

#[test]
fn baskets() {
    let mut items = array![];
    for i in 0_u32..1120 {
        items.append(i);
    }
    assert!(histogram(items.span()) == 89040);
}

#[test]
fn keys() {
    let rows = array![(-1, 1), (3, 7), (-1, -1), (0, 0), (3, 2)];
    assert!(
        points(rows.span()) == array![(0, 0, 0), (3, 0, 9), (-1, 0, 0)],
    );
}

#[test]
#[should_panic(expected: ('u64_add Overflow',))]
fn overflow() {
    let _ = credit(array![(4, 1), (9, 0), (4, 0xffffffffffffffff)].span());
}
