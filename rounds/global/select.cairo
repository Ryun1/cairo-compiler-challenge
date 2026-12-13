pub fn select(flag: bool, a: u8, b: u16) -> u32 {
    let x: u64 = if flag { a.into() } else { b.into() };
    (x + 513).try_into().unwrap()
}
