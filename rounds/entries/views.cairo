use core::dict::Felt252Dict;
use core::num::traits::{CheckedAdd, CheckedSub};

pub fn score(ref dict: Felt252Dict<felt252>, k: felt252, v: felt252) -> felt252 {
    let n = dict.get(k);
    dict.insert(k, n + v);
    n
}

pub fn set(ref dict: Felt252Dict<felt252>, k: felt252, v: felt252) -> felt252 {
    dict.insert(k, v);
    dict.get(k)
}

pub fn twice(ref dict: Felt252Dict<felt252>, k: felt252) -> felt252 {
    dict.get(k) + dict.get(k)
}

pub fn increase(ref dict: Felt252Dict<u64>, k: felt252, v: u64) -> bool {
    let n = dict.get(k);
    if let Some(next) = n.checked_add(v) {
        dict.insert(k, next);
        true
    } else {
        false
    }
}

pub fn decrease(ref dict: Felt252Dict<u32>, k: felt252, v: u32) -> bool {
    let n = dict.get(k);
    if let Some(next) = n.checked_sub(v) {
        dict.insert(k, next);
        true
    } else {
        false
    }
}

pub fn increment(ref dict: Felt252Dict<u32>, k: felt252) -> bool {
    let n = dict.get(k);
    if let Some(next) = n.checked_add(1) {
        dict.insert(k, next);
        true
    } else {
        false
    }
}

pub fn decrement(ref dict: Felt252Dict<u32>, k: felt252) -> bool {
    let n = dict.get(k);
    if let Some(next) = n.checked_sub(1) {
        dict.insert(k, next);
        true
    } else {
        false
    }
}
