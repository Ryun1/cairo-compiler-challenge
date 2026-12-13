pub fn nested(x: u8) -> u8 {
    if x < 10 { 0 } else if x < 20 { x - 10 + 240 } else { 1 }
}
