pub fn body(n: u32, a: u8, b: u16, acc: u64) -> u64 {
    let x: u64 = a.into();
    let y: u64 = b.into();
    let mut total = acc;
    for _ in 0..n {
        let width: u32 = (x + y).try_into().unwrap();
        total += width.into();
    };
    total
}
