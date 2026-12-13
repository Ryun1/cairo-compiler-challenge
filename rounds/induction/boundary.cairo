pub fn boundary(i: u128) -> u128 {
    if i < 0xffffffffffffffffffffffffffffffff { i + 1 } else { i }
}
