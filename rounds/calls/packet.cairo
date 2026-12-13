pub fn packet(a: u8, b: u16, c: u8, d: u16) -> (u32, u32, u32, u32, u32, u32) {
    combine(a.into(), b.into(), c.into(), d.into())
}

fn combine(a: u64, b: u64, c: u64, d: u64) -> (u32, u32, u32, u32, u32, u32) {
    (
        (a + b).try_into().unwrap(),
        (a + c).try_into().unwrap(),
        (a + d).try_into().unwrap(),
        (b + c).try_into().unwrap(),
        (b + d).try_into().unwrap(),
        (c + d).try_into().unwrap(),
    )
}
