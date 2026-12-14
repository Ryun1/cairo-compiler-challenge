use core::num::traits::OverflowingSub;

pub fn unchanged(a: u64, b: u64) -> (u64, u64) {
    if a < b { (a, b) } else { (a, b) }
}

pub fn swapped(a: u64, b: u64) -> (u64, u64) {
    if a < b { (a, b) } else { (b, a) }
}

pub fn identical(a: u64, b: u64) -> Option<(u64, u64)> {
    if a == b { Some((a, b)) } else { Some((a, b)) }
}

pub fn variant(a: u64, b: u64) -> Option<u64> {
    if a == b { Some(a) } else { None }
}

pub fn different(a: u64, b: u64) -> bool {
    if a < b { true } else { false }
}

pub fn live(a: u64, b: u64) -> u64 {
    let (value, bad) = a.overflowing_sub(b);
    if bad { value } else { value }
}

pub fn eager(a: u64, b: u64, c: u64, d: u64) -> (u64, u64) {
    let x = a + b;
    let y = c - d;
    if x < y { (a, c) } else { (a, c) }
}

pub fn logged(a: u64, b: u64) -> (Array<u64>, u64) {
    let mut events = array![];
    if a < b { events.append(a); } else { events.append(b); }
    events.append(a);
    (events, a)
}

pub fn priority(a: u64, b: u64) -> (Array<u64>, u64) {
    let mut events = array![b];
    let (x, y) = if a < b { (a, b) } else { (a, b) };
    events.append(x);
    (events, y)
}

pub fn route(a: u64, b: u64) -> u64 {
    if a < b { panic_with_felt252('below'); }
    if a == b { panic_with_felt252('equal'); }
    a
}
