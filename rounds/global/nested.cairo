pub fn nested(f: bool, g: bool, a: u8, b: u16) -> (u64, u32) {
    let x: u64 = if f { a.into() } else { b.into() };
    let y: u64 = if g { x } else { 80000 };
    (x, (y + 17).try_into().unwrap())
}
