pub fn felt(a: u8, b: u16, c: u8, d: u16) -> (u32, u32, u32, u32, u32, u32) {
    sums_felt((a.into(), b.into(), c.into(), d.into()))
}

fn sums_felt(p: (felt252, felt252, felt252, felt252)) -> (u32, u32, u32, u32, u32, u32) {
    let (a,b,c,d) = p;
    (
        (a + b).try_into().unwrap(),
        (a + c).try_into().unwrap(),
        (a + d).try_into().unwrap(),
        (b + c).try_into().unwrap(),
        (b + d).try_into().unwrap(),
        (c + d).try_into().unwrap(),
    )
}
