use starknet::{ClassHash, ContractAddress};

#[derive(Copy, Drop, Serde)]
pub struct Ticket {
    route: ContractAddress,
    hash: ClassHash,
    quote: u256,
}

#[inline(never)]
pub fn direct(a:u32,b:u32,c:u32,d:u32,e:u32) -> (u32,u32) {
    let data = array![a,b,c,d,e].span().slice(1,3).slice(1,2);
    (*data.at(0), *data.at(1))
}

#[inline(never)]
pub fn typed(prefix:felt252, payload:Ticket, suffix:felt252) -> Option<Ticket> {
    let mut data = array![prefix];
    payload.serialize(ref data);
    data.append(suffix);
    let mut part = data.span().slice(1,4);
    Serde::deserialize(ref part)
}

#[inline(never)]
pub fn framed(prefix:felt252, payload:Ticket, suffix:felt252) -> Option<(Ticket, felt252)> {
    let mut data = array![prefix,4];
    payload.serialize(ref data);
    data.append(suffix);
    let mut frame = data.span();
    frame.pop_front()?;
    let mut part: Span<felt252> = Serde::deserialize(ref frame)?;
    let row = Serde::deserialize(ref part)?;
    Some((row, *frame.pop_front()?))
}
