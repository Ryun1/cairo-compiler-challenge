pub fn chain(a: u8, b: u16) -> u32 {
    let n = stage(a,b);
    n.try_into().unwrap()
}

#[inline(never)]
fn stage(a: u8, b: u16) -> felt252 {
    part(b) * 256 + Into::<u8, felt252>::into(a)
}

#[inline(never)]
fn part(b: u16) -> felt252 {
    b.into()
}
