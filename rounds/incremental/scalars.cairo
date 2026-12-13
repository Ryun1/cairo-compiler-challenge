#[inline(never)]
pub fn repeated_product(x: felt252, y: felt252) -> felt252 {
    x * y + x * y
}

#[inline(never)]
pub fn checked_word(x: u16) -> u32 {
    let wide: u128 = x.into();
    wide.try_into().unwrap()
}

#[inline(never)]
pub fn checked_byte(x: u16) -> Option<u8> {
    let wide: u128 = x.into();
    wide.try_into()
}

#[inline(never)]
pub fn loop_body(mut x: felt252, y: felt252, n: u32) -> felt252 {
    for _ in 0..n {
        x = x * y + x * y;
    };
    x
}

#[cfg(test)]
mod tests {
    use super::{checked_word, checked_byte, repeated_product, loop_body};

    #[test]
    fn conversion_loop() {
        let mut sum = 0_u32;
        for i in 0..256_u16 {
            sum += checked_word(i);
        };
        assert!(sum == 32640);
        assert!(checked_word(65535) == 65535);
    }

    #[test]
    fn range_rejection() {
        assert!(checked_byte(255) == Some(255));
        assert!(checked_byte(256) == None);
        assert!(checked_byte(65535) == None);
    }

    #[test]
    fn field_reuse() {
        assert!(repeated_product(-1, 1) == -2);
        assert!(loop_body(7, 3, 0) == 7);
        assert!(loop_body(7, 3, 128) == 341418514722567557733182642738791368478544875703628171435155413250313248165);
    }
}
