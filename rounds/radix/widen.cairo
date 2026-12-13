pub fn widen(a: u64, b: u64) -> u128 {
    let x: u128 = a.into();
    let y: u128 = b.into();
    x * y
}
