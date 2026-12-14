use core::num::traits::CheckedSub;

#[inline(never)]
pub fn head(input: Span<u256>, count: u32) -> Option<Span<u256>> {
    let head = input.slice(0, count);
    let width = input.len().checked_sub(count)?;
    let _ = input.slice(count, width);
    Some(head)
}

#[inline(never)]
pub fn tail(input: Span<u256>, count: u32) -> Option<Span<u256>> {
    let _ = input.slice(0, count);
    let width = input.len().checked_sub(count)?;
    Some(input.slice(count, width))
}

#[inline(never)]
pub fn strict(input: Span<u256>, count: u32) -> Option<Span<u256>> {
    let head = input.slice(0, count);
    let width = input.len().checked_sub(count)?;
    let tail = input.slice(count, width);
    if tail.is_empty() { Some(head) } else { None }
}

#[inline(never)]
pub fn different(input: Span<u256>, other: Span<u256>, count: u32) -> Option<Span<u256>> {
    let head = input.slice(0, count);
    let width = other.len().checked_sub(count)?;
    let _ = input.slice(count, width);
    Some(head)
}

#[inline(never)]
pub fn nonzero(input: Span<u256>, count: u32) -> Option<Span<u256>> {
    let _ = input.slice(1, count);
    let width = input.len().checked_sub(count)?;
    Some(input.slice(count, width))
}

#[inline(never)]
pub fn changed(input: Span<u256>, count: u32, offset: u32) -> Option<Span<u256>> {
    let head = input.slice(0, count);
    let width = input.len().checked_sub(offset)?;
    let _ = input.slice(count, width);
    Some(head)
}

#[inline(never)]
pub fn count_only(input: Span<u256>, from: u32, count: u32) -> usize {
    input.slice(from, count).len()
}

#[inline(never)]
pub fn live(input: Span<u256>, count: u32) -> Option<(Span<u256>, Span<u256>)> {
    let head = input.slice(0, count);
    let width = input.len().checked_sub(count)?;
    let tail = input.slice(count, width);
    Some((head, tail))
}
