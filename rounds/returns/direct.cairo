pub fn direct(a: u16) -> u32 {
    let n = widen(a);
    (n + 65535).try_into().unwrap()
}

#[inline(never)]
fn widen(a: u16) -> u64 {
    a.into()
}
