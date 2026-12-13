#[feature("corelib-internal-use")]
pub fn live(x: u8) -> u8 {
    match core::integer::u8_overflowing_sub(x, 10) {
        Result::Ok(k) => k,
        Result::Err(y) => y,
    }
}
