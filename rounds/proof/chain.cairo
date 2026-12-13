pub fn chain(a: u8, b: u8, c: u16) -> u32 {
    let x: u64 = a.into();
    let y: u64 = b.into();
    let z: u64 = c.into();
    let total = x + y + z + 70000;
    (total - 50000).try_into().unwrap()
}
