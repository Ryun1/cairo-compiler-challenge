use core::dict::Felt252Dict;
use core::testing::get_available_gas;

#[inline(never)]
fn update(ref map: Felt252Dict<felt252>, key: felt252, value: felt252) {
    let prior = map.get(key);
    map.insert(key, prior + value);
}

#[test]
#[available_gas(200000)]
fn direct() {
    let mut map: Felt252Dict<felt252> = Default::default();
    let key = 0xaa;
    let prior = map.get(key);
    map.insert(key, prior + 2);
    let before = get_available_gas();
    let _ = map.squash();
    let after = get_available_gas();
    assert(after == before + 4050, 'direct refund');
}

#[test]
#[available_gas(200000)]
fn called() {
    let mut map: Felt252Dict<felt252> = Default::default();
    update(ref map, 0x22, 3);
    let before = get_available_gas();
    let _ = map.squash();
    let after = get_available_gas();
    assert(after == before + 4050, 'callee refund');
}

#[test]
#[available_gas(200000)]
fn two_calls() {
    let mut map: Felt252Dict<felt252> = Default::default();
    update(ref map, 0x22, 3);
    update(ref map, 0x22, 7);
    let before = get_available_gas();
    let _ = map.squash();
    let after = get_available_gas();
    assert(after == before + 12150, 'composed refund');
}
