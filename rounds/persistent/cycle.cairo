#[inline(always)]
fn recurse(n: u32) -> u32 {
    if n == 0 { return 0; }
    recurse(n - 1)
}

pub fn invoke(n: u32) -> u32 {
    recurse(n)
}
