pub fn words(a: u32, b: u32, c: u32, d: u32) -> u128 {
    let x: u128 = a.into();
    let y: u128 = b.into();
    let z: u128 = c.into();
    x * 0x1000000000000000000000000 + y * 0x10000000000000000 + z * 0x100000000 + d.into()
}
