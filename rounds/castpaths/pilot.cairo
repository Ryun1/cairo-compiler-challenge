use starknet::{ContractAddress,ClassHash};

#[inline(never)]
pub fn same(x:i64) -> i64 {
    let f:felt252 = x.into();
    f.try_into().unwrap()
}
#[inline(never)]
pub fn grow(x:i64) -> i128 {
    let f:felt252 = x.into();
    f.try_into().unwrap()
}
#[inline(never)]
pub fn grow_unsigned(x:u64) -> i128 {
    let f:felt252 = x.into();
    f.try_into().unwrap()
}
#[inline(never)]
pub fn smaller(x:i64) -> Option<i32> {
    let f:felt252 = x.into();
    f.try_into()
}
#[inline(never)]
pub fn smaller_mixed(x:i64) -> Option<u32> {
    let f:felt252 = x.into();
    f.try_into()
}
#[inline(never)]
pub fn addr(x:ContractAddress) -> ContractAddress {
    let f:felt252=x.into();
    f.try_into().unwrap()
}
#[inline(never)]
pub fn clas(x:ClassHash) -> ClassHash {
    let f:felt252=x.into();
    f.try_into().unwrap()
}
#[inline(never)]
pub fn both(x:felt252) -> Option<(u32,u64,u128)> {
    let qty:u32 = x.try_into()?;
    let qty64:u64=x.try_into()?;
    let qty128:u128=x.try_into()?;
    Some((qty,qty64,qty128))
}
#[inline(never)]
pub fn both_signed(x:felt252) -> Option<(i32,i64,i128)> {
    let qty:i32 = x.try_into()?;
    let qty64:i64=x.try_into()?;
    let qty128:i128=x.try_into()?;
    Some((qty,qty64,qty128))
}
#[inline(never)]
pub fn down(x:felt252) -> Option<(u128,u64,u32)> {
    let qty128:u128=x.try_into()?;
    let qty64:u64=x.try_into()?;
    let qty:u32=x.try_into()?;
    Some((qty128,qty64,qty))
}
#[inline(never)]
pub fn reject(x:felt252) -> bool {
    if let Some(_)=TryInto::<felt252,u64>::try_into(x) {return true;}
    if let Some(_)=TryInto::<felt252,u16>::try_into(x) {return true;}
    false
}
#[inline(never)]
pub fn limbs(x:felt252) -> Option<u128> {
    let n:u256=x.into();
    if n.high!=0 {return None;}
    let m:u128=x.try_into()?;
    Some(m)
}
#[derive(Copy,Drop,Serde)]
struct Fill {
    side:i8,
    price:i64,
    who:ContractAddress,
    size:u64,
    time:i32
}
#[inline(never)]
pub fn save(order: Fill) -> Option<Fill>{
    let mut frame = array![];
    order.serialize(ref frame);
    let mut wire=frame.span();
    Serde::deserialize(ref wire)
}
