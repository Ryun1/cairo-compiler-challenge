pub fn paired(a: u64, b: u64) -> (u128, u128, u128, u128) {
    let (q, r) = core::num::traits::DivRem::div_rem(
        core::integer::u128_byte_reverse(a.into()), 0x10000000000000000,
    );
    let (s, t) = core::num::traits::DivRem::div_rem(
        core::integer::u128_byte_reverse(b.into()), 0x10000000000000000,
    );
    (q, r, s, t)
}
