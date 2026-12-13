pub fn unknown(a: u16, b: felt252, flag: bool) -> Option<u32> {
    choose(a,b,flag).try_into()
}

#[inline(never)]
fn choose(a: u16, b: felt252, flag: bool) -> felt252 {
    if flag { a.into() } else { b }
}
