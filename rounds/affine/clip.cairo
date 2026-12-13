pub fn clip(x: u8) -> u8 {
    if x < 100 { 0 } else { x - 100 + 40 }
}
