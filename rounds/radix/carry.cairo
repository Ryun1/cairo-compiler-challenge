pub fn carry(x: u64) -> u128 {
    let a: u128 = x.into();
    a * 0x10000000000000002
}
