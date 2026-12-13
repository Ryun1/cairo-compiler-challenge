pub fn flat(a: u8, b: u16, c: u8, d: u16) -> (u32, u32, u32, u32, u32, u32) {
    sums_flat(a.into(), b.into(), c.into(), d.into())
}

fn sums_flat(a: felt252, b: felt252, c: felt252, d: felt252) -> (u32, u32, u32, u32, u32, u32) {
    (
        (a + b).try_into().unwrap(),
        (a + c).try_into().unwrap(),
        (a + d).try_into().unwrap(),
        (b + c).try_into().unwrap(),
        (b + d).try_into().unwrap(),
        (c + d).try_into().unwrap(),
    )
}
