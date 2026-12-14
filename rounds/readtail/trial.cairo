pub fn all(s: Span<felt252>) -> (felt252, felt252, felt252, Span<felt252>) {
    (*s.at(0), *s.at(1), *s.at(2), s.slice(3, s.len()-3))
}
pub fn opt(s: Span<felt252>) -> Option<(felt252, felt252, felt252, Span<felt252>)> {
    Some((*s.get(0)?.unbox(), *s.get(1)?.unbox(), *s.get(2)?.unbox(), s.slice(3, s.len()-3)))
}
pub fn last(s: Span<u256>) -> (u256, Span<u256>) {
    (*s.at(7), s.slice(8,s.len()-8))
}
pub fn mixed(s: Span<u32>) -> (u32,u32,Span<u32>) {
    (*s.at(3),*s.at(1),s.slice(4,s.len()-4))
}
pub fn update(ref s: Span<u64>) -> Option<(u64,u64,u64)> {
    let a = *s.get(0)?.unbox();
    let b = *s.get(1)?.unbox();
    let c = *s.get(2)?.unbox();
    s = s.slice(3,s.len()-3);
    Some((a,b,c))
}
