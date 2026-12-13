pub fn digit(i: u8) -> u8 {
    if i < 10 { i + '0' } else { i - 10 + 'a' }
}
