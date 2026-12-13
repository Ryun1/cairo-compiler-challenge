pub fn reverse(x: u8) -> u32 {
    let y: u32 = x.into();
    if y < 10 { 0 } else { (y - 10) * 4 + 3 }
}
