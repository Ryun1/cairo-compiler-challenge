pub fn wide(a: u64, b: u64) -> u256 {
    let x: u128 = a.into();
    let y: u128 = b.into();
    core::num::traits::WideMul::wide_mul(x, y)
}
