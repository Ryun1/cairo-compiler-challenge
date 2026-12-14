use core::dict::{Felt252Dict, Felt252DictTrait};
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
pub fn tally(ref dict: Felt252Dict<u64>, k: felt252, v: u64) -> u64 {
    let n = dict.get(k);
    dict.insert(k, n + v);
    n
}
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
