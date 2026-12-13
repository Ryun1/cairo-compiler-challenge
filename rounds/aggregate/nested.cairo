pub fn nested(a: u8, b: u16, c: u8, d: u16) -> (u32, u32, u32, u32, u32, u32) {
    sums_nested(Packet { lo: (a.into(), b.into()), hi: (c.into(), d.into()) })
}

fn sums_nested(p: Packet) -> (u32, u32, u32, u32, u32, u32) {
    let Packet { lo: (a, b), hi: (c, d) } = p;
    (
        (a + b).try_into().unwrap(),
        (a + c).try_into().unwrap(),
        (a + d).try_into().unwrap(),
        (b + c).try_into().unwrap(),
        (b + d).try_into().unwrap(),
        (c + d).try_into().unwrap(),
    )
}

#[derive(Copy, Drop)]
struct Packet { lo: (u64, u64), hi: (u64, u64) }
