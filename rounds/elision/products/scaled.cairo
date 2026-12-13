pub fn scale(x:u64, y:u64) -> u256 {
    let a:u256=x.into();
    let b:u256=y.into();
    a*b / 100
}
