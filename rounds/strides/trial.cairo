#[inline(never)]
pub fn pairs(raw: Span<felt252>, count: usize) -> Option<felt252> {
    let mut i = 0;
    let mut total = 0;
    while i < count {
        let rate = *raw.get(i)?.unbox();
        let size = *raw.get(i + 1)?.unbox();
        total += rate * size;
        i += 2;
    };
    Some(total)
}
