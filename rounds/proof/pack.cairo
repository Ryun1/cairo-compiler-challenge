pub fn pack(top: u8, low: u8) -> u16 {
    let a: u32 = top.into();
    let b: u32 = low.into();
    (a * 256 + b).try_into().unwrap()
}
