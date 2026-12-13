use core::num::traits::DivRem;
pub fn split(x: u128) -> (u32,u32,u64) {
    let (top,lo) = DivRem::div_rem(x, 0x10000000000000000);
    let (a,b) = DivRem::div_rem(top, 0x100000000);
    (a.try_into().unwrap(),b.try_into().unwrap(),lo.try_into().unwrap())
}
