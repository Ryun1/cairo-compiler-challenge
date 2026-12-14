use core::dict::{Felt252Dict, Felt252DictEntryTrait, SquashedFelt252DictImpl};
use core::nullable;
use core::num::traits::{CheckedAdd, CheckedSub};

#[inline(never)]
fn different(a: felt252, b: felt252) -> Array<(felt252, felt252, felt252)> {
    let mut d: Felt252Dict<felt252> = Default::default();
    d.insert(a, 7);
    let x = d.get(b);
    assert!(x == if a == b { 7 } else { 0 });
    d.squash().into_entries()
}

#[test]
fn equal_keys() {
    assert!(different(7, 7) == array![(7, 0, 7)]);
}

#[test]
fn unequal_keys() {
    assert!(different(7, 6) == array![(6, 0, 0), (7, 0, 7)]);
}

#[test]
fn another_dictionary() {
    let mut a: Felt252Dict<felt252> = Default::default();
    let mut b: Felt252Dict<felt252> = Default::default();
    a.insert(55, 12);
    let x = b.get(55);
    b.insert(56, 15);
    let y = a.get(56);
    assert!(x == 0 && y == 0);
    assert!(a.squash().into_entries() == array![(55, 0, 12), (56, 0, 0)]);
    assert!(b.squash().into_entries() == array![(55, 0, 0), (56, 0, 15)]);
}

#[inline(never)]
fn conditional(mut d: Felt252Dict<u8>, k: felt252, yes: bool) -> Array<(felt252, u8, u8)> {
    let n = d.get(k);
    if yes {
        d.insert(k, 4);
    }
    assert!(n == 0);
    d.squash().into_entries()
}

#[test]
fn optional_write() {
    assert!(conditional(Default::default(), -1, false) == array![(-1, 0, 0)]);
    assert!(conditional(Default::default(), -1, true) == array![(-1, 0, 4)]);
}

#[inline(never)]
fn reenter(ref map: Felt252Dict<felt252>, k: felt252) {
    map.insert(k, 42);
}

#[test]
fn intervening_function() {
    let mut map: Felt252Dict<felt252> = Default::default();
    map.insert(4, 21);
    reenter(ref map, 4);
    assert!(map.get(4) == 42);
    assert!(map.squash().into_entries() == array![(4, 0, 42)]);
}

#[test]
fn chain() {
    let mut d: Felt252Dict<felt252> = Default::default();
    let a = d.get(56);
    d.insert(56, 11);
    let b = d.get(56);
    let c = d.get(56);
    d.insert(56, 0);
    assert!(a == 0 && b == 11 && c == 11);
    assert!(d.squash().into_entries() == array![(56, 0, 0)]);
}

#[test]
fn boolean() {
    let mut d: Felt252Dict<bool> = Default::default();
    d.insert(7, true);
    assert!(d.get(7));
    assert!(d.squash().into_entries() == array![(7, false, true)]);
}

#[test]
fn boxed() {
    let mut d = Default::default();
    d.insert(10, nullable::nullable_from_box(BoxTrait::new(777_felt252)));
    assert!(d[10].deref() == 777);
}

#[test]
fn mutable_array() {
    let mut d = Default::default();
    d.insert(10, NullableTrait::new(array![1, 2, 3]));
    let (entry, value) = d.entry(10);
    assert!(value.deref() == array![1, 2, 3]);
    d = entry.finalize(NullableTrait::new(array![]));
    let (_, value) = d.entry(10);
    assert!(value.deref().is_empty());
}

#[inline(never)]
fn debit(ref d: Felt252Dict<u32>, k: felt252, amount: u32) -> bool {
    let before = d.get(k);
    if let Some(after) = before.checked_sub(amount) {
        d.insert(k, after);
        true
    } else {
        false
    }
}

#[test]
fn overdraft() {
    let mut d: Felt252Dict<u32> = Default::default();
    d.insert(13, 40);
    assert!(debit(ref d, 13, 30));
    assert!(!debit(ref d, 13, 11));
    assert!(d.squash().into_entries() == array![(13, 0, 10)]);
}

#[test]
#[should_panic(expected: ('u32_sub Overflow',))]
fn underflow() {
    let mut d: Felt252Dict<u32> = Default::default();
    let old = d.get(0);
    d.insert(0, old - 1);
}

#[inline(never)]
fn checked_steps(ref d: Felt252Dict<u32>, k: felt252, x: u32, y: u32) -> Option<u32> {
    let a = d.get(k).checked_add(x)?;
    d.insert(k, a);
    let b = d.get(k).checked_sub(y)?;
    d.insert(k, b);
    Some(d.get(k))
}

#[test]
fn partial_write() {
    let mut d: Felt252Dict<u32> = Default::default();
    assert!(checked_steps(ref d, 11, 20, 4) == Some(16));
    assert!(checked_steps(ref d, 11, 0xffffffff, 0).is_none());
    assert!(checked_steps(ref d, 11, 6, 23).is_none());
    assert!(d.squash().into_entries() == array![(11, 0, 22)]);
}

#[test]
fn trim_endpoints() {
    let mut d: Felt252Dict<u32> = Default::default();
    d.insert(71, 0xffffffff);
    assert!(!increment(ref d, 71));
    assert!(decrement(ref d, 71));
    assert!(increment(ref d, 71));
    assert!(!decrement(ref d, 72));
    assert!(d.squash().into_entries() == array![(71, 0, 0xffffffff), (72, 0, 0)]);
}

#[inline(never)]
fn increment(ref dict: Felt252Dict<u32>, k: felt252) -> bool {
    let n = dict.get(k);
    if let Some(next) = n.checked_add(1) {
        dict.insert(k, next);
        true
    } else {
        false
    }
}

#[inline(never)]
fn decrement(ref dict: Felt252Dict<u32>, k: felt252) -> bool {
    let n = dict.get(k);
    if let Some(next) = n.checked_sub(1) {
        dict.insert(k, next);
        true
    } else {
        false
    }
}
