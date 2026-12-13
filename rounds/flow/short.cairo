// The loop bound and early return point vary independently at runtime.
#[inline(never)]
fn fill(count: u8, stop: u8) -> u8 {
    let base = starknet::storage_access::storage_base_address_from_felt252(selector!("data"));
    for i in 0..count {
        if i == stop { return i; }
        starknet::Store::<u8>::write_at_offset(0, base, i, i + 1).unwrap();
    };
    count
}

#[inline(never)]
fn observe(expected: u8) {
    let base = starknet::storage_access::storage_base_address_from_felt252(selector!("data"));
    for i in 0..expected {
        assert!(starknet::Store::<u8>::read_at_offset(0, base, i) == Ok(i + 1));
    };
    assert!(starknet::Store::<u8>::read_at_offset(0, base, expected) == Ok(0));
}

fn check(count: u8, stop: u8, expected: u8) {
    assert!(fill(count, stop) == expected);
    observe(expected);
}

#[test]
fn empty() { check(0, 255, 0); }
#[test]
fn single() { check(1, 255, 1); }
#[test]
fn pair() { check(2, 255, 2); }
#[test]
fn odd() { check(3, 255, 3); }
#[test]
fn limit() { check(255, 255, 255); }
#[test]
fn before_first() { check(255, 0, 0); }
#[test]
fn before_second() { check(255, 1, 1); }
#[test]
fn before_third() { check(255, 2, 2); }
#[test]
fn before_last() { check(255, 254, 254); }
