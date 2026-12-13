use starknet::{ContractAddress, ClassHash};

#[inline(never)]
pub fn index(a: u32, b: u32, c: u32) -> u32 {
    let data = array![a, b, c];
    *data.at(1)
}

#[inline(never)]
pub fn gather(a: u32, b: u32, c: u32) -> (u32, u32) {
    let data = array![a, b, c];
    (*data.at(2), *data.at(0))
}

#[inline(never)]
pub fn spans(a: u32, b: u32, c: u32) -> (u32, u32) {
    let mut data = array![a, b, c].span();
    (*data.pop_front().unwrap(), *data.pop_back().unwrap())
}

#[inline(never)]
pub fn views(a: u32, b: u32, c: u32) -> Option<(u32, u32)> {
    let mut data = array![a, b, c].span();
    Some((*data.pop_front()?, *data.pop_back()?))
}

#[inline(never)]
pub fn partial(a: u32, b: u32, c: u32) -> (u32, Span<u32>) {
    let mut data = array![a, b, c].span();
    (*data.pop_front().unwrap(), data)
}

#[inline(never)]
pub fn packed(a: u32, b: i64, c: u32) -> Option<(u32, i64, u64)> {
    let mut data = array![a.into(), b.into(), c.into()].span();
    let x: u32 = Serde::deserialize(ref data)?;
    let y: i64 = Serde::deserialize(ref data)?;
    let z: u64 = Serde::deserialize(ref data)?;
    Some((x, y, z))
}

#[derive(Copy, Drop, Serde)]
struct Pair {
    x: i32,
    y: u64,
}

#[inline(never)]
pub fn pair(a: Pair) -> Option<Pair> {
    let mut data = array![];
    a.serialize(ref data);
    let mut data = data.span();
    Serde::deserialize(ref data)
}

#[derive(Copy, Drop, Serde)]
struct Payment {
    sender: ContractAddress,
    asset: ClassHash,
    amount: u256,
    nonce: u64,
}

#[inline(never)]
pub fn payment(a: Payment) -> Option<Payment> {
    let mut data = array![];
    a.serialize(ref data);
    let mut data = data.span();
    Serde::deserialize(ref data)
}

#[inline(never)]
pub fn consume(a: u32, b: u32, c: u32) -> Option<u32> {
    let mut data = array![a, b, c];
    data.pop_front()
}
