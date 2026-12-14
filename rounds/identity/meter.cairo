#[inline(never)]
fn snapshot(input: Span<felt252>) -> Span<felt252> {
    let copy: Array<felt252> = input.into();
    copy.span()
}

#[inline(never)]
fn explicit(input: Span<felt252>) -> Span<felt252> {
    let mut out = array![];
    for item in input {
        core::gas::withdraw_gas().expect('explicit');
        out.append(*item);
    }
    out.span()
}

#[test]
fn explicit_charge() {
    let data = array![1, 2, 3, 4].span();
    assert!(explicit(data) == data);
}

// These two tests intentionally distinguish the metering policies.
#[test]
#[available_gas(20000000)]
fn sees_charge() {
    let data = array![1, 2, 3, 4, 5, 6, 7, 8, 9, 10].span();
    let before = core::testing::get_available_gas();
    let copy = snapshot(data);
    let after = core::testing::get_available_gas();
    assert(before > after + 10000, 'copy was not charged');
    assert!(copy == data);
}

#[test]
#[available_gas(35000)]
#[should_panic(expected: ('Out of gas',))]
fn insufficient() {
    let data = array![1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16].span();
    let copy = snapshot(data);
    assert!(copy.len() == 16);
}
