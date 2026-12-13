pub fn ceiling(x: u128) -> u128 {
    if 0xfffffffffffffffffffffffffffffffe < x {
        x - 123
    } else {
        x + 1
    }
}
