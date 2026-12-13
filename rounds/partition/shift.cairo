pub fn shift(x: u8) -> u8 {
    if x < 100 { x + 100 } else { x - 100 }
}
