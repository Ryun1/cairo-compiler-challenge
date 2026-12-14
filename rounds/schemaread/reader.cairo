// Read a four-field wire schema before converting to local widths.
#[derive(Copy, Drop, Serde, PartialEq)]
pub struct Receipt {
    pub channel: u8,
    pub epoch: u32,
    pub count: u16,
    pub amount: u64,
}

#[derive(Copy, Drop, Serde)]
struct ExchangeFill {
    market: u64,
    epoch: u64,
    quantity: u64,
    price: u128,
}

#[inline(never)]
pub fn decode(mut raw: Span<felt252>) -> Option<(Receipt, Span<felt252>)> {
    let fill: ExchangeFill = Serde::deserialize(ref raw)?;
    let channel: u8 = fill.market.try_into()?;
    let epoch: u32 = fill.epoch.try_into()?;
    let count: u16 = fill.quantity.try_into()?;
    let amount: u64 = fill.price.try_into()?;
    Some((Receipt { channel, epoch, count, amount }, raw))
}

#[inline(never)]
pub fn total(mut raw: Span<felt252>, channel: u8) -> Option<u128> {
    let mut value = 0_u128;
    while !raw.is_empty() {
        let (event, tail) = decode(raw)?;
        if event.channel == channel {
            value += event.amount.into() * event.count.into();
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
pub fn convert(line: (u128, u128)) -> Option<(u32, u32)> {
    let (a, b) = line;
    let units: u64 = a.try_into()?;
    let price: u64 = b.try_into()?;
    Some((units.try_into()?, price.try_into()?))
}

#[inline(never)]
pub fn invoice(rows: Span<(u128, u128)>) -> Option<u128> {
    let mut value = 0_u128;
    for line in rows {
        let (units, price) = convert(*line)?;
        value += units.into() * price.into();
    };
    Some(value)
}

fn inputs(n: u32) -> Span<felt252> {
    let mut words = array![131, 6];
    for i in 0..n {
        let channel: u64 = (i % 4).into();
        let amount: u128 = (i + 1).into();
        ExchangeFill { market: channel, epoch: i.into(), quantity: 2, price: amount }.serialize(ref words);
    }
    words.append(1);
    words.span().slice(2, 4 * n)
}

fn lines(n: u32, end: u128) -> Span<(u128, u128)> {
    let mut words = array![];
    for i in 0..n {
        words.append((i.into(), 3));
    }
    words.append((end, 3));
    words.span()
}

#[test]
fn totals() {
    assert!(total(inputs(512), 1) == Some(65536));
}

#[test]
fn empty() {
    assert!(first(inputs(0)).is_none());
}

#[test]
fn singleton() {
    assert!(first(inputs(1)) == Some(Receipt { channel: 0, epoch: 0, count: 2, amount: 1 }));
}

#[test]
fn truncated() {
    assert!(total(inputs(512).slice(0, 2047), 1).is_none());
}

#[test]
fn channel() {
    assert!(total(array![256, 0, 2, 123].span(), 0).is_none());
}

#[test]
fn oversized() {
    assert!(total(array![1, 0, 2, 0x10000000000000000].span(), 1).is_none());
}

#[test]
fn hostile() {
    assert!(total(array![1, -1, 2, 3].span(), 1).is_none());
}

#[test]
fn maximum() {
    assert!(total(array![255, 0xffffffff, 1, 0xffffffffffffffff].span(), 255) == Some(0xffffffffffffffff));
}

#[test]
fn billed() {
    assert!(invoice(lines(512, 512)) == Some(393984));
}

#[test]
fn disputed() {
    assert!(invoice(lines(512, 0x100000000)).is_none());
}
