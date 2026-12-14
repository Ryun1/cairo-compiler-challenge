// Select only the fields consumed by a quote, skipping the accounts and nonce.
// The input is a stream of eight-field records in their ordinary Serde order.
#[derive(Copy, Drop, PartialEq, Serde)]
pub struct Quote {
    pub deadline: felt252,
    pub memo: felt252,
    pub asset: felt252,
    pub amount: felt252,
    pub fee: felt252,
}

#[inline(never)]
fn advance(ref row: Span<felt252>) -> Option<Quote> {
    let deadline = *row.get(5)?.unbox();
    let memo = *row.get(7)?.unbox();
    let asset = *row.get(2)?.unbox();
    let amount = *row.get(3)?.unbox();
    let fee = *row.get(4)?.unbox();
    row = row.slice(8, row.len() - 8);
    Some(Quote { deadline, memo, asset, amount, fee })
}

pub fn quote(mut row: Span<felt252>) -> Option<Quote> {
    advance(ref row)
}

#[inline(never)]
pub fn total(mut rows: Span<felt252>, asset: felt252, now: u64) -> Option<(u128, u128)> {
    let mut amount = 0_u128;
    let mut fees = 0_u128;
    while !rows.is_empty() {
        let q = advance(ref rows)?;
        let deadline: u64 = q.deadline.try_into()?;
        if q.asset == asset && q.memo != 0 && now <= deadline {
            amount += q.amount.try_into()?;
            fees += q.fee.try_into()?;
        }
    };
    Some((amount, fees))
}

#[derive(Copy, Drop, PartialEq, Serde)]
pub struct Route {
    pub owner: felt252,
    pub nonce: felt252,
    pub destination: felt252,
    pub memo: felt252,
}

#[inline(never)]
pub fn routing(row: Span<felt252>) -> (Route, Span<felt252>) {
    (
        Route { owner: *row.at(0), nonce: *row.at(6), destination: *row.at(1), memo: *row.at(7) },
        row.slice(8, row.len() - 8),
    )
}

#[inline(never)]
pub fn routes(mut rows: Span<felt252>, owner: felt252) -> Array<Route> {
    let mut out = array![];
    while !rows.is_empty() {
        let (route, remaining) = routing(rows);
        rows = remaining;
        if route.owner == owner {
            out.append(route);
        }
    };
    out
}

fn batch(n: u32) -> Span<felt252> {
    let mut input = array![100, 200];
    for i in 0..n {
        let owner: felt252 = (i % 4).into();
        let asset: felt252 = (i % 2).into();
        let nonce: felt252 = i.into();
        (owner, 7, asset, 20, 3, 500, nonce, -1).serialize(ref input);
    }
    input.append(255);
    input.span().slice(2, 8 * n)
}

fn check(out: Array<Route>) {
    assert!(out.len() == 64);
    for i in 0_u32..64 {
        let expected = Route { owner: 0, nonce: (i * 4).into(), destination: 7, memo: -1 };
        assert!(*out.at(i) == expected);
    }
}

fn expected() -> Quote {
    Quote { deadline: 500, memo: -1, asset: 0, amount: 20, fee: 3 }
}

#[test]
fn empty() {
    assert!(quote(batch(0)).is_none());
    assert!(total(batch(0), 1, 500) == Some((0, 0)));
}

#[test]
fn one() {
    assert!(quote(batch(1)) == Some(expected()));
}

#[test]
fn lengths() {
    let input = batch(2);
    for n in 0_u32..8 {
        assert!(quote(input.slice(0, n)).is_none());
    }
    for n in 8_u32..17 {
        assert!(quote(input.slice(0, n)) == Some(expected()));
    }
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
fn selected() {
    check(routes(batch(256), 0))
}

#[test]
fn incomplete() {
    assert!(total(batch(256).slice(0, 2047), 1, 500).is_none());
}

#[test]
fn invalid_amount() {
    let input = array![0, 1, 1, -1, 3, 400, 1234, 1];
    assert!(total(input.span(), 1, 300).is_none());
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn missing() {
    let _ = routing(array![0, 1, 1, -1, 3, 400, 5].span());
}

#[test]
fn cursor() {
    let input = batch(3);
    let mut view = input.slice(0, 23);
    assert!(advance(ref view) == Some(expected()));
    assert!(view == input.slice(8, 15));
    assert!(advance(ref view) == Some(Quote { asset: 1, ..expected() }));
    assert!(view == input.slice(16, 7));
    assert!(advance(ref view).is_none());
    assert!(view == input.slice(16, 7));
}
