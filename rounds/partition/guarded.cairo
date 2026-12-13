pub fn guarded(x: u8) -> u8 {
    if x < 10 { x + 48 } else if x < 36 { x - 10 + 97 } else { 0 }
}
