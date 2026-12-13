#[derive(Copy,Drop,Serde)]
struct Same { key: u8, amount: u64, enabled: bool }

#[inline(never)]
fn debit(mut data: Span<felt252>, mut total:u128) -> u128 {
    while !data.is_empty() {
        let row: Same = Serde::deserialize(ref data).expect('missing');
        if row.enabled { total -= row.amount.into(); };
    };
    total
}

#[inline(never)]
fn same_width(mut data: Span<felt252>, mut total:u64) -> u64 {
    while !data.is_empty() {
        let row: Same = Serde::deserialize(ref data).expect('missing');
        if row.enabled { total += row.amount; };
    };
    total
}

#[inline(never)]
fn track(mut data: Span<felt252>, mut total:u128) -> Array<u128> {
    let mut trace = array![];
    while !data.is_empty() {
        let row: Same = Serde::deserialize(ref data).expect('missing');
        if row.enabled { total += row.amount.into(); };
        trace.append(total);
    };
    trace
}

#[inline(never)]
fn two(mut data: Span<felt252>, mut total:u128) -> u128 {
    while !data.is_empty() {
        let row: Same = Serde::deserialize(ref data).expect('missing');
        if row.enabled { total += row.amount.into(); total += row.key.into(); };
    };
    total
}

#[test]
fn control_debit() {
    assert!(debit(array![1,3,1,2,7,0,3,4,2].span(),11)==4);
}

#[test]
#[should_panic(expected: ('u64_add Overflow',))]
fn control_same() {
    same_width(array![1,3,1,2,1,1,3,4,1].span(),18446744073709551612);
}

#[test]
fn control_trace() {
    assert!(track(array![1,3,1,2,7,0,3,4,2].span(),11)==array![14,14,18]);
}

#[test]
fn control_two() {
    assert!(two(array![1,3,1,2,7,0,3,4,2].span(),11)==22);
}
