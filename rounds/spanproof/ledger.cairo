use starknet::{ClassHash, ContractAddress};

#[derive(Copy, Drop, Serde, PartialEq)]
pub struct Ticket {
    route: ContractAddress,
    market: ClassHash,
    quote: u256,
}

#[inline(never)]
fn unpack(ticket: Ticket, before: felt252, after: felt252) -> Option<Ticket> {
    let mut out = array![before];
    ticket.serialize(ref out);
    out.append(after);
    let mut fields = out.span().slice(1, 4);
    Serde::deserialize(ref fields)
}

#[inline(never)]
fn read(ticket: Ticket, before: felt252, after: felt252) -> Option<(Ticket, felt252)> {
    let mut out = array![before, 4];
    ticket.serialize(ref out);
    out.append(after);
    let mut frame = out.span();
    frame.pop_front()?;
    let mut fields: Span<felt252> = Serde::deserialize(ref frame)?;
    let decoded: Ticket = Serde::deserialize(ref fields)?;
    Some((decoded, *frame.pop_front()?))
}

#[inline(never)]
pub fn load(rows: Span<Ticket>, tagged: bool) -> Option<Array<Ticket>> {
    let mut decoded = array![];
    for row in rows {
        let trailer: felt252 = (*row.quote.low).into();
        if tagged {
            let (ticket, tag) = read(*row, 0x111, trailer)?;
            if tag != trailer {
                return None;
            }
            decoded.append(ticket);
        } else {
            decoded.append(unpack(*row, 0x111, trailer)?);
        }
    }
    Some(decoded)
}

fn run(n: u32, tagged: bool) {
    let route = 0x31.try_into().unwrap();
    let market = 0x13.try_into().unwrap();
    let mut rows = array![];
    for i in 0..n {
        let quote = u256 { low: i.into(), high: 0x41 };
        rows.append(Ticket { route, market, quote });
    }
    assert!(load(rows.span(), tagged).unwrap() == rows);
}

#[test]
fn empty() {
    run(0, true);
}

#[test]
fn one() {
    run(1, false);
}

#[test]
fn one_frame() {
    run(1, true);
}

#[test]
fn batch() {
    run(96, false);
}

#[test]
fn batch_frame() {
    run(96, true);
}

#[test]
fn large() {
    run(256, false);
}

#[test]
fn large_frame() {
    run(256, true);
}
