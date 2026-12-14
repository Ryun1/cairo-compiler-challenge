/// Compute comparable after-fee quotes and retain the original order invariant.
pub fn quotes(rows: Span<(u64, u64, u64)>) -> Array<(u64, u64)> {
    let mut result = array![];
    for row in rows {
        let (a, b, fee) = *row;
        let left = a + fee;
        let right = b + fee;
        if left < right && a >= b { panic_with_felt252('order'); }
        result.append((left, right));
    };
    result
}
