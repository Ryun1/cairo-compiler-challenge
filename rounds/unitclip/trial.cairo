use core::num::traits::CheckedSub;

pub fn front(s: Span<felt252>) -> Span<felt252> {
    s.slice(1, s.len() - 1)
}
pub fn back(s: Span<felt252>) -> Span<felt252> {
    s.slice(0, s.len() - 1)
}
pub fn first(s: Span<felt252>) -> (felt252, Span<felt252>) {
    (*s.at(0), s.slice(1, s.len() - 1))
}
pub fn two(s: Span<felt252>) -> Span<felt252> {
    s.slice(2, s.len() - 2)
}
pub fn other(s: Span<felt252>, t: Span<felt252>) -> Option<Span<felt252>> {
    Some(s.slice(1, t.len().checked_sub(1)?))
}
