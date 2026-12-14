pub fn narrow(x: felt252) -> Option<u8> {
    let word: u64 = x.try_into()?;
    word.try_into()
}

pub fn split(x: felt252) -> Option<u32> {
    let amount: u128 = x.try_into()?;
    amount.try_into()
}

pub fn signed(x: i128) -> Option<i8> {
    let quantity: i64 = x.try_into()?;
    quantity.try_into()
}

pub fn expose(x: felt252) -> Option<(u8, u16, u32, u64)> {
    let wide: u64 = x.try_into()?;
    let mid: u32 = wide.try_into()?;
    let low: u16 = mid.try_into()?;
    let small: u8 = low.try_into()?;
    Some((small, low, mid, wide))
}

pub fn field_signed(x: felt252) -> Option<i8> {
    let wide: i32 = x.try_into()?;
    wide.try_into()
}

pub fn different(x: felt252) -> Result<u8, felt252> {
    let Some::<u64>(word) = x.try_into() else { return Err('word'); };
    let Some::<u8>(byte) = word.try_into() else { return Err('byte'); };
    Ok(byte)
}
