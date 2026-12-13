pub fn full(a: u128, b: u16, flag: bool) -> u128 {
    as_field(a,b,flag).try_into().unwrap()
}

#[inline(never)]
fn as_field(a: u128, b: u16, flag: bool) -> felt252 {
    if flag { a.into() } else { b.into() }
}
