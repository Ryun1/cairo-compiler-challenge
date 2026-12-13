pub fn changing(n: u32, a: u8, b: u16, acc: u64) -> u64 {
    shift(n, (a.into(), b.into()), acc)
}

fn shift(n: u32, pair: (u64,u64), acc: u64) -> u64 {
    if n == 0 {
        return acc;
    }
    let (a,b) = pair;
    let width: u32 = (a + b).try_into().unwrap();
    shift(n - 1, (a + 1, b), acc + width.into())
}
