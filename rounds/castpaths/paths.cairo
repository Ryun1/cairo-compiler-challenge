use starknet::{ContractAddress, ClassHash};

#[inline(never)]
pub fn direct(x: i32) -> Option<i64> {
    let raw: felt252 = x.into();
    raw.try_into()
}

#[inline(never)]
pub fn partial(x: i128) -> Option<u32> {
    let raw: felt252 = x.into();
    raw.try_into()
}

#[inline(never)]
pub fn grow(x: felt252) -> Option<(u32, u64, u128)> {
    let a: u32 = x.try_into()?;
    let b: u64 = x.try_into()?;
    let c: u128 = x.try_into()?;
    Some((a, b, c))
}

#[inline(never)]
pub fn signed(x: felt252) -> Option<(i32, i64, i128)> {
    let a: i32 = x.try_into()?;
    let b: i64 = x.try_into()?;
    let c: i128 = x.try_into()?;
    Some((a, b, c))
}

#[inline(never)]
pub fn shrink(x: felt252) -> Option<(u128, u64, u32)> {
    let a: u128 = x.try_into()?;
    let b: u64 = x.try_into()?;
    let c: u32 = x.try_into()?;
    Some((a, b, c))
}

#[inline(never)]
pub fn fallback(x: felt252) -> bool {
    if let Some(_) = TryInto::<felt252, i32>::try_into(x) {
        return true;
    }
    TryInto::<felt252, u16>::try_into(x).is_some()
}

#[inline(never)]
pub fn split(x: i128) -> u256 {
    let raw: felt252 = x.into();
    raw.into()
}

#[inline(never)]
pub fn owner(x: ContractAddress) -> Option<ContractAddress> {
    let raw: felt252 = x.into();
    raw.try_into()
}

#[inline(never)]
pub fn market(x: ClassHash) -> Option<ClassHash> {
    let raw: felt252 = x.into();
    raw.try_into()
}
