pub fn array_at(s: Span<felt252>) -> (felt252, felt252, felt252, felt252) {
    (*s.at(3), *s.at(7), *s.at(1), *s.at(5))
}
pub fn array_get(s: Span<felt252>) -> Option<(felt252, felt252, felt252, felt252)> {
    Some((*s.get(3)?.unbox(), *s.get(7)?.unbox(), *s.get(1)?.unbox(), *s.get(5)?.unbox()))
}
pub fn array_pop(mut s: Span<felt252>) -> Option<(felt252, felt252, felt252, felt252)> {
    Some((*s.pop_front()?, *s.pop_front()?, *s.pop_front()?, *s.pop_front()?))
}
pub fn contiguous(s: Span<felt252>) -> Option<(felt252, felt252, felt252, felt252)> {
    Some((*s.get(0)?.unbox(), *s.get(1)?.unbox(), *s.get(2)?.unbox(), *s.get(3)?.unbox()))
}
