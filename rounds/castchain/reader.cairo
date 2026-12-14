// Decode wire values using their declared widths before narrowing
// to the local channel and amount domains.
#[derive(Copy, Drop, Serde, PartialEq)]
pub struct Receipt {
    pub channel: u8,
    pub amount: u64,
}

#[inline(never)]
pub fn decode(mut raw: Span<felt252>) -> Option<(Receipt, Span<felt252>)> {
    let wire_channel: u64 = Serde::deserialize(ref raw)?;
    let channel: u8 = wire_channel.try_into()?;
    let wire_amount: u128 = Serde::deserialize(ref raw)?;
    let amount: u64 = wire_amount.try_into()?;
    Some((Receipt { channel, amount }, raw))
}

#[inline(never)]
pub fn total(mut raw: Span<felt252>, channel: u8) -> Option<u128> {
    let mut value = 0_u128;
    while !raw.is_empty() {
        let (event, tail) = decode(raw)?;
        if event.channel == channel {
            value += event.amount.into();
        }
        raw = tail;
    };
    Some(value)
}

#[inline(never)]
pub fn first(raw: Span<felt252>) -> Option<Receipt> {
    let (event, _) = decode(raw)?;
    Some(event)
}

#[inline(never)]
pub fn convert(line: u128) -> Option<u32> {
    let units: u64 = line.try_into()?;
    units.try_into()
}

#[inline(never)]
pub fn invoice(rows: Span<u128>) -> Option<u128> {
    let mut value = 0_u128;
    for line in rows {
        value += convert(*line)?.into();
    };
    Some(value)
}

fn inputs(n: u32) -> Span<felt252> {
    let mut words = array![131, 6];
    for i in 0..n {
        let channel: u64 = (i % 4).into();
        let amount: u128 = (i + 1).into();
        (channel, amount).serialize(ref words);
    }
    words.append(1);
    words.span().slice(2, 2 * n)
}

fn lines(n: u32, end: u128) -> Span<u128> {
    let mut words = array![];
    for i in 0..n {
        words.append(i.into());
    }
    words.append(end);
    words.span()
}

#[test]
fn totals() {
    assert!(total(inputs(512), 1) == Some(32768));
}

#[test]
fn empty() {
    assert!(first(inputs(0)).is_none());
}

#[test]
fn singleton() {
    assert!(first(inputs(1)) == Some(Receipt { channel: 0, amount: 1 }));
}

#[test]
fn truncated() {
    assert!(total(inputs(512).slice(0, 1023), 1).is_none());
}

#[test]
fn channel() {
    assert!(total(array![256, 123].span(), 0).is_none());
}

#[test]
fn oversized() {
    assert!(total(array![1, 0x10000000000000000].span(), 1).is_none());
}

#[test]
fn hostile() {
    assert!(total(array![1, -1].span(), 1).is_none());
}

#[test]
fn maximum() {
    assert!(total(array![255, 0xffffffffffffffff].span(), 255) == Some(0xffffffffffffffff));
}

#[test]
fn billed() {
    assert!(invoice(lines(512, 512)) == Some(131328));
}

#[test]
fn disputed() {
    assert!(invoice(lines(512, 0x100000000)).is_none());
}
