pub fn recur(n: u32, a: u8, b: u16, acc: u64) -> u64 {
    fold(n, a.into(), b.into(), acc)
}

fn fold(n: u32, a: u64, b: u64, acc: u64) -> u64 {
    if n == 0 {
        return acc;
    }
    let width: u32 = (a + b).try_into().unwrap();
    let next = acc + width.into();
    fold(n - 1, a, b, next)
}
