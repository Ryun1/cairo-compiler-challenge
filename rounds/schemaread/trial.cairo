#[derive(Copy, Drop, Serde)]
struct Epoch {
    a0: u64,
    a1: u64,
    a2: u64,
    a3: u64,
}

#[inline(never)]
pub fn epoch(mut raw: Span<felt252>) -> Option<((u8, u16, u32, u8), Span<felt252>)> {
    let row: Epoch = Serde::deserialize(ref raw)?;
    let v0: u8 = row.a0.try_into()?;
    let v1: u16 = row.a1.try_into()?;
    let v2: u32 = row.a2.try_into()?;
    let v3: u8 = row.a3.try_into()?;
    Some(((v0, v1, v2, v3), raw))
}
