// Price / quantity columns, sorted by price. An expensive line can stop
// processing before its quantity is fetched.
#[inline(never)]
pub fn quote(raw: Span<u32>, limit: u32) -> Option<(u128, usize)> {
    let mut total = 0_u128;
    let mut i = 0;
    while i < raw.len() {
        let price = *raw.at(i);
        if price > limit { return Some((total, i)); }
        let units = *raw.get(i + 1)?.unbox();
        total += price.into() * units.into();
        i += 2;
    };
    Some((total, i))
}

// Rows of quantity, price, tax. The explicit endpoint is independent
// of the span. Report which component was missing, even past the end.
#[inline(never)]
pub fn settle(raw: Span<u32>, end: usize) -> Result<u128, usize> {
    let mut i = 0;
    let mut total = 0_u128;
    while i < end {
        let Some(quantity) = raw.get(i) else { return Err(i); };
        let Some(price) = raw.get(i + 1) else { return Err(i + 1); };
        let Some(tax) = raw.get(i + 2) else { return Err(i + 2); };
        total += (*quantity.unbox()).into() * (*price.unbox()).into() + (*tax.unbox()).into();
        i += 3;
    };
    Ok(total)
}

// Packed four-column rows, starting at an independent integer range.
#[inline(never)]
pub fn balances(raw: Span<felt252>, count: usize, market: felt252) -> Option<felt252> {
    let mut total = 0;
    for row in 0..count {
        let i = 4 * row;
        let venue = *raw.get(i)?.unbox();
        let price = *raw.get(i + 1)?.unbox();
        let quantity = *raw.get(i + 2)?.unbox();
        let fee = *raw.get(i + 3)?.unbox();
        if market == venue { total += price * quantity + fee; }
    };
    Some(total)
}

fn offers(n: u32) -> Span<u32> {
    let mut raw = array![37, 41];
    for i in 0..n {
        raw.append(i + 1);
        raw.append(2);
    }
    raw.append(97);
    raw.span().slice(2, 2 * n)
}

fn invoice(n: u32) -> Span<u32> {
    let mut raw = array![37];
    for i in 0..n {
        raw.append(2);
        raw.append(i + 1);
        raw.append(1);
    }
    raw.append(97);
    raw.span().slice(1, 3 * n)
}

fn trades(n: u32) -> Span<felt252> {
    let mut raw = array![11, 13, 17];
    for i in 0..n {
        raw.append((i % 2).into());
        raw.append(i.into());
        raw.append(2);
        raw.append(1);
    }
    raw.append(101);
    raw.span().slice(3, 4 * n)
}

#[test]
fn all() {
    assert!(quote(offers(512), 512) == Some((262656, 1024)));
}

#[test]
fn partial() {
    assert!(quote(offers(512), 255) == Some((65280, 510)));
}

#[test]
fn empty() {
    assert!(quote(offers(0), 5) == Some((0, 0)));
}

#[test]
fn truncated() {
    assert!(quote(offers(512).slice(0, 1023), 512).is_none());
}

#[test]
fn skip_last() {
    assert!(quote(offers(512).slice(0, 1023), 511) == Some((261632, 1022)));
}

#[test]
fn paid() {
    assert!(settle(invoice(512), 1536) == Ok(263168));
}

#[test]
fn missing() {
    assert!(settle(invoice(512).slice(0, 1535), 1536) == Err(1535));
}

#[test]
fn short() {
    assert!(settle(invoice(2), 7) == Err(6));
}

#[test]
fn filtered() {
    assert!(balances(trades(512), 512, 0) == Some(130816));
}

#[test]
fn late_failure() {
    assert!(balances(trades(512).slice(0, 2047), 512, 0).is_none());
}

#[inline(never)]
fn report(rows: Span<(felt252, u32)>, prices: Span<u32>, n: usize) -> Array<felt252> {
    let mut events = array![];
    let mut i = 0;
    while i < n {
        events.append(i.into());
        let Some(head) = rows.get(i) else { break; };
        let (item, quantity) = *head.unbox();
        events.append(item);
        let Some(first) = prices.get(i) else { break; };
        events.append(quantity.into() * (*first.unbox()).into());
        let Some(tail) = rows.get(i + 1) else { break; };
        let (next, count) = *tail.unbox();
        events.append(next);
        let Some(second) = prices.get(i + 1) else { break; };
        events.append(count.into() * (*second.unbox()).into());
        i += 2;
    }
    events
}

#[test]
fn prefix_events() {
    let rows = array![(90,1), (1,2), (3,4), (5,6), (7,8), (99,99)].span().slice(1,4);
    let prices = array![11, 13, 17, 19].span();
    assert!(report(rows, prices, 4) == array![0,1,22,3,52,2,5,102,7,152]);
    assert!(report(rows.slice(0,3), prices, 4) == array![0,1,22,3,52,2,5,102]);
    assert!(report(rows, prices.slice(0,3), 4) == array![0,1,22,3,52,2,5,102,7]);
    assert!(report(rows, prices.slice(0,2), 4) == array![0,1,22,3,52,2,5]);
}

#[inline(never)]
fn checked(rows: Span<felt252>, n: usize) -> felt252 {
    let mut i = 0;
    let mut value = 0;
    while i < n {
        let tag = *rows.get(i).expect('missing tag').unbox();
        if tag == 0 { core::panic_with_felt252('bad tag'); }
        let amount = *rows.get(i + 1).expect('missing amount').unbox();
        value += tag * amount;
        i += 2;
    }
    value
}

#[test]
#[should_panic(expected: ('missing tag',))]
fn absent_tag() { checked(array![1,2,3,4].span(), 6); }

#[test]
#[should_panic(expected: ('missing amount',))]
fn absent_amount() { checked(array![1,2,3,4,5].span(), 6); }

#[test]
#[should_panic(expected: ('bad tag',))]
fn invalid_tag() { checked(array![1,2,3,4,0].span(), 6); }
