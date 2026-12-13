pub fn merged(x: u8, flag: bool) -> u32 {
    let y: u32 = if flag { 999 } else { x.into() };
    if y < 10 { y + 48 } else { y - 10 }
}
