#[derive(Copy, Drop, PartialEq, Serde)]
pub struct Record {
    pub source: felt252,
    pub destination: felt252,
    pub asset: felt252,
    pub amount: felt252,
    pub fee: felt252,
    pub deadline: felt252,
    pub nonce: felt252,
    pub memo: felt252,
}

#[inline(never)]
pub fn required(s: Span<felt252>) -> Record {
    Record {
        source: *s.at(0),
        destination: *s.at(1),
        asset: *s.at(2),
        amount: *s.at(3),
        fee: *s.at(4),
        deadline: *s.at(5),
        nonce: *s.at(6),
        memo: *s.at(7),
    }
}

#[inline(never)]
pub fn optional(s: Span<felt252>) -> Option<Record> {
    Some(
        Record {
            source: *s.get(0)?.unbox(),
            destination: *s.get(1)?.unbox(),
            asset: *s.get(2)?.unbox(),
            amount: *s.get(3)?.unbox(),
            fee: *s.get(4)?.unbox(),
            deadline: *s.get(5)?.unbox(),
            nonce: *s.get(6)?.unbox(),
            memo: *s.get(7)?.unbox(),
        },
    )
}

#[inline(never)]
pub fn total(mut data: Span<felt252>, asset: felt252, now: u64) -> Option<(u128, u128)> {
    let mut sum = 0_u128;
    let mut fees = 0_u128;
    while !data.is_empty() {
        let request = optional(data)?;
        let until: u64 = request.deadline.try_into()?;
        if request.asset == asset && now <= until {
            sum += request.amount.try_into()?;
            fees += request.fee.try_into()?;
        }
        data = data.slice(8, data.len() - 8);
    };
    Some((sum, fees))
}

#[inline(never)]
pub fn outgoing(mut data: Span<felt252>, owner: felt252) -> Array<Record> {
    let mut out = array![];
    while !data.is_empty() {
        let row = required(data);
        if row.source == owner {
            out.append(row);
        }
        data = data.slice(8, data.len() - 8);
    };
    out
}

fn request(i: u32) -> Record {
    Record {
        source: (i % 4).into(),
        destination: 7,
        asset: (i % 2).into(),
        amount: 20,
        fee: 3,
        deadline: 500,
        nonce: i.into(),
        memo: -1,
    }
}

fn batch(n: u32) -> Span<felt252> {
    let mut input = array![12345, 99];
    for i in 0..n {
        request(i).serialize(ref input);
    }
    input.append(123456);
    input.span().slice(2, 8 * n)
}

fn check(rows: Array<Record>, n: u32) {
    assert!(rows.len() == n / 4);
    for i in 0..n / 4 {
        assert!(*rows.at(i) == request(i * 4));
    }
}

#[test]
fn empty() {
    assert!(total(batch(0), 1, 100) == Some((0, 0)));
    assert!(optional(batch(0)).is_none());
}

#[test]
fn first() {
    let input = batch(1);
    assert!(required(input) == request(0));
    assert!(optional(input) == Some(request(0)));
}

#[test]
fn short_batch() {
    assert!(total(batch(8), 1, 500) == Some((80, 12)));
}

#[test]
fn amounts() {
    assert!(total(batch(256), 1, 500) == Some((2560, 384)));
}

#[test]
fn expired() {
    assert!(total(batch(256), 1, 501) == Some((0, 0)));
}

#[test]
fn outgoing_records() {
    check(outgoing(batch(256), 0), 256);
}

#[test]
fn incomplete() {
    let data = batch(256).slice(0, 2047);
    assert!(total(data, 1, 500).is_none());
}

#[test]
fn invalid_amount() {
    let input = array![0, 1, 1, -1, 3, 400, 1234, 1];
    assert!(total(input.span(), 1, 300).is_none());
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn missing_word() {
    let _ = required(batch(1).slice(0, 7));
}
