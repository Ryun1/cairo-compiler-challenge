#[inline(never)]
fn pull(ref input: Span<u16>) -> Option<u16> {
    Some(*input.pop_front()?)
}

#[inline(always)]
fn pick(ref first: Span<u16>, ref second: Span<u16>) -> Option<u16> {
    if let Some(value) = pull(ref first) {
        return Some(value);
    }
    pull(ref second)
}

#[inline(never)]
pub fn queued(mut first: Span<u16>, mut second: Span<u16>, mut total: u64) -> u64 {
    while let Some(value) = pick(ref first, ref second) {
        total += value.into();
    };
    total
}
