pub fn array_at(s: Span<felt252>) -> (felt252, felt252, felt252, felt252) {
    (*s.at(0), *s.at(1), *s.at(2), *s.at(3))
}
pub fn array_get(s: Span<felt252>) -> Option<(felt252, felt252, felt252, felt252)> {
    Some((*s.get(0)?.unbox(), *s.get(1)?.unbox(), *s.get(2)?.unbox(), *s.get(3)?.unbox()))
}
pub fn array_pop(mut s: Span<felt252>) -> Option<(felt252, felt252, felt252, felt252)> {
    Some((*s.pop_front()?, *s.pop_front()?, *s.pop_front()?, *s.pop_front()?))
}
pub fn array_multi(mut s: Span<felt252>) -> Option<(felt252, felt252, felt252, felt252)> {
    let [a,b,c,d] = s.multi_pop_front::<4>()?.unbox();
    Some((a,b,c,d))
}
