pub fn complement(x: u16) -> u32 {
    let wide: u32 = x.into();
    65535 - wide
}
