pub fn pair(mut raw: Span<felt252>) -> Option<((u8, u32), Span<felt252>)> {
    let (code, time): (u64, u64) = Serde::deserialize(ref raw)?;
    Some(((code.try_into()?, time.try_into()?), raw))
}

pub fn last(mut raw: Span<felt252>) -> Option<((u8, u32), Span<felt252>)> {
    let code: u64 = (*raw.pop_back()?).try_into()?;
    let time: u64 = (*raw.pop_back()?).try_into()?;
    Some(((code.try_into()?, time.try_into()?), raw))
}

pub fn live(a: u128, b: u128) -> Option<(u8, u32, u64)> {
    let first: u64 = a.try_into()?;
    let second: u64 = b.try_into()?;
    let x: u8 = first.try_into()?;
    let y: u32 = second.try_into()?;
    Some((x, y, first))
}

pub fn classify(a: u128, b: u128) -> Result<u8, felt252> {
    let Some::<u64>(first) = a.try_into() else { return Err('first'); };
    let Some::<u64>(_) = b.try_into() else { return Err('second'); };
    let Some::<u8>(x) = first.try_into() else { return Err('first'); };
    Ok(x)
}
