// A branch may append to an older window, including a nonzero start.
#[inline(never)]
pub fn branch(a: u32, b: u32, c: u32, d: u32, left: bool) -> (u32, u32, u32, u32) {
    let mut xs = array![a, b, c];
    let old = xs.span();
    let first = xs.pop_front().unwrap();
    let tail = xs.span();
    if left {
        xs.append(d);
        let fresh = xs.span();
        (first, *tail.at(0), *fresh.at(2), *old.at(2))
    } else {
        xs.append(a);
        let fresh = xs.span();
        (first, *tail.at(1), *fresh.at(2), *old.at(1))
    }
}

#[inline(never)]
pub fn cursor(a: u32, b: u32, c: u32, d: u32) -> (u32, u32, u32, u32, usize) {
    let mut xs = array![a, b, c, d];
    let mut old = xs.span();
    let high = *old.pop_back().unwrap();
    let low = *old.pop_front().unwrap();
    let saved = old;
    xs.append(a);
    let mid = *old.pop_back().unwrap();
    xs.append(high);
    (low, high, mid, *saved.at(0), old.len())
}

#[inline(always)]
fn scalar(x: felt252) -> felt252 { 2 * x + 1 }

#[inline(always)]
fn nested(x: felt252, choose: bool) -> felt252 {
    if choose { return scalar(x); }
    let next = scalar(x);
    scalar(next)
}

#[inline(never)]
pub fn caller(x: felt252, choose: bool) -> (felt252, felt252, felt252) {
    let first = nested(x, choose);
    let second = nested(first, true);
    let third = nested(second, false);
    (first, second, third)
}

#[inline(always)]
fn check(active: bool, x: felt252) -> felt252 {
    assert(active, 'halt');
    x
}

#[inline(never)]
pub fn skipped(x: felt252) -> felt252 {
    let z = check(false, x);
    let y = scalar(z);
    let v = scalar(y);
    let w = scalar(v);
    w + 1
}

#[inline(never)]
pub fn message() {
    panic!("A whole set of packed words crosses several 31-byte boundaries and ends here.");
}

#[test]
fn branches() {
    assert!(branch(1, 2, 3, 4, true) == (1, 2, 4, 3));
    assert!(branch(1, 2, 3, 4, false) == (1, 3, 1, 2));
    assert!(cursor(1, 2, 3, 4) == (1, 4, 3, 2, 1));
}

#[test]
fn repeated() {
    assert!(caller(0, true) == (1, 3, 15));
    assert!(caller(1, false) == (7, 15, 63));
}

#[test]
#[should_panic(expected: ('halt',))]
fn no_return() {
    skipped(27);
}

#[test]
#[should_panic(expected: "A whole set of packed words crosses several 31-byte boundaries and ends here.")]
fn preserved_message() {
    message();
}
