pub fn translate(x: u8) -> u32 {
    let y: u32 = x.into();
    y + 91 - 17 + 2048 - 32
}
