pub fn stride(x: u8) -> u32 {
    let y: u32 = x.into();
    ((y + 7) * 5 + 3) * 11 + 6
}
