pub fn restore(x: u128) -> u128 {
    let (q, r) = core::num::traits::DivRem::div_rem(x, 0x10000000000000000);
    0x10000000000000000 * q + r
}
