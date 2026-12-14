pub fn first(a: Span<felt252>) -> Option<felt252> {
    if a.is_empty() { return None; }
    Some(*a.at(0))
}

pub fn last(mut a: Span<u256>) -> Option<(u256, Span<u256>)> {
    if a.is_empty() { return None; }
    Some((*a.pop_back().unwrap(), a))
}

pub fn next(ref a: Span<u64>) -> Option<u64> {
    if a.is_empty() { return None; }
    Some(*a.pop_front().unwrap())
}

pub fn different(a: Span<u64>, b: Span<u64>) -> Option<u64> {
    if a.is_empty() { return None; }
    Some(*b.at(0))
}

pub fn updated(mut a: Span<u64>) -> Option<u64> {
    let _ = a.pop_front()?;
    Some(*a.pop_front()?)
}
