use core::integer::u128_byte_reverse;
use core::num::traits::DivRem;

fn to_words(word: u64) -> (u32, u32) {
    let reversed = u128_byte_reverse(word.into()) / 0x10000000000000000;
    let (high, low) = DivRem::div_rem(reversed, 0x100000000);
    (high.try_into().unwrap(), low.try_into().unwrap())
}

pub fn pair(a: u64, b: u64) -> ((u32, u32), (u32, u32)) {
    (to_words(a), to_words(b))
}
