pub fn diff(a: u8, b: u8) -> u16 {
    let x: felt252 = a.into();
    let y: felt252 = b.into();
    (x + 255 - y).try_into().unwrap()
}
