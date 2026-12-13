pub fn index(x: u8) -> u32 {
    let y: u32 = x.into();
    (y * 4 + 32) * 8 - 256
}
