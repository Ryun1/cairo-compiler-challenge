use core::num::traits::DivRem;
pub fn split(x: u64) -> (u32,u32) {
    let (hi,lo) = DivRem::div_rem(x, 0x100000000);
    (hi.try_into().unwrap(),lo.try_into().unwrap())
}
