pub fn partial(a: u16, b: bool) -> Option<u8> {
    maybe(a, b).try_into()
}

#[inline(never)]
fn maybe(a: u16, b: bool) -> felt252 {
    if b { 255 } else { a.into() }
}
