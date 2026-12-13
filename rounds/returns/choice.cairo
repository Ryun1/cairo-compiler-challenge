pub fn choice(a: u8, b: u16, first: bool) -> u32 {
    let n = pick(a, b, first);
    (n + 65535).try_into().unwrap()
}

#[inline(never)]
fn pick(a: u8, b: u16, first: bool) -> u64 {
    if first { return a.into(); }
    b.into()
}
