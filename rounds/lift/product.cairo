pub fn product(a: u32, b: u32, c: u32) -> u64 {
    let x: felt252 = a.into();
    let y: felt252 = b.into();
    let z: felt252 = c.into();
    (x * y + z).try_into().unwrap()
}
