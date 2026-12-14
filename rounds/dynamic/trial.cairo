pub fn decode(ref packet: Span<felt252>) -> Option<Span<felt252>> {
    Serde::deserialize(ref packet)
}

pub fn one(mut packet: Span<felt252>) -> Option<Span<felt252>> {
    Serde::deserialize(ref packet)
}

pub fn first(mut packet: Span<felt252>) -> Option<felt252> {
    let mut data: Span<felt252> = Serde::deserialize(ref packet)?;
    Some(*data.pop_front()?)
}

pub fn next(ref packet: Span<felt252>) -> Option<felt252> {
    let _: Span<felt252> = Serde::deserialize(ref packet)?;
    Some(*packet.pop_front()?)
}

pub fn vectors(ref packet: Span<felt252>) -> Option<Span<u32>> {
    Serde::deserialize(ref packet)
}

pub fn list(ref packet: Span<felt252>) -> Option<Array<felt252>> {
    Serde::deserialize(ref packet)
}

pub fn exact(mut packet: Span<felt252>) -> Option<Span<felt252>> {
    let data: Span<felt252> = Serde::deserialize(ref packet)?;
    if packet.is_empty() { Some(data) } else { None }
}

pub fn skip_count(mut packet: Span<felt252>) -> Option<u32> {
    let _: Span<felt252> = Serde::deserialize(ref packet)?;
    Some(packet.len())
}

pub fn width(mut packet: Span<felt252>) -> Option<u32> {
    let data: Span<felt252> = Serde::deserialize(ref packet)?;
    Some(data.len())
}

pub fn flag(mut packet: Span<felt252>) -> bool {
    let result: Option<Span<felt252>> = Serde::deserialize(ref packet);
    result.is_some()
}
