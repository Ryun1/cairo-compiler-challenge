pub fn partial(x: u64, y: u64) -> Option<u64> {
    let a: u128 = x.into();
    let b: u128 = y.into();
    (a * b).try_into()
}
