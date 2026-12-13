use starknet::{ClassHash, ContractAddress};

#[derive(Copy, Drop, Serde, PartialEq)]
pub struct Position {
    owner: ContractAddress,
    market: ClassHash,
    amount: u256,
    delta: i64,
    expiry: u32,
}

#[derive(Copy, Drop, Serde, PartialEq)]
pub struct Reading {
    channel: u16,
    value: i32,
}

#[inline(never)]
pub fn roundtrip(row: Position) -> Option<Position> {
    let mut data = array![];
    row.serialize(ref data);
    let mut frame = data.span();
    Serde::deserialize(ref frame)
}

#[inline(never)]
pub fn compact(reading: Reading) -> Option<Reading> {
    let mut data = array![];
    reading.serialize(ref data);
    let mut frame = data.span();
    Serde::deserialize(ref frame)
}

#[inline(never)]
pub fn import(rows: Span<Position>) -> Option<Array<Position>> {
    let mut loaded = array![];
    for row in rows {
        loaded.append(roundtrip(*row)?);
    }
    Some(loaded)
}

#[inline(never)]
pub fn collect(rows: Span<Reading>) -> Option<Array<Reading>> {
    let mut loaded = array![];
    for row in rows {
        loaded.append(compact(*row)?);
    }
    Some(loaded)
}

fn run(n: u32) {
    let owner = 17.try_into().unwrap();
    let market = 123.try_into().unwrap();
    let mut rows = array![];
    for i in 0..n {
        let signed: i64 = i.into();
        let amount = u256 { high: 1, low: i.into() };
        rows.append(Position { owner, market, amount, delta: signed - 12, expiry: i });
    }
    let imported = import(rows.span()).unwrap();
    assert!(imported == rows);
}

fn sensors(n: u32) {
    let mut rows = array![];
    for i in 0..n {
        let signed: i32 = i.try_into().unwrap();
        rows.append(Reading { channel: 17, value: signed - 12 });
    }
    assert!(collect(rows.span()).unwrap() == rows);
}

#[test]
fn empty() {
    run(0);
}

#[test]
fn single() {
    run(1);
}

#[test]
fn batch() {
    run(96);
}

#[test]
fn large() {
    run(256);
}

#[test]
fn compact_96() {
    sensors(96);
}

#[test]
fn compact_256() {
    sensors(256);
}

#[test]
fn extrema() {
    let row = Position {
        owner: 123.try_into().unwrap(),
        market: 19.try_into().unwrap(),
        amount: 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff,
        delta: -9223372036854775808,
        expiry: 4294967295,
    };
    assert!(roundtrip(row) == Some(row));
    let sensor = Reading { channel: 65535, value: -2147483648 };
    assert!(compact(sensor) == Some(sensor));
}
