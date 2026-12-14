// Array views over an activity stream. Inputs keep sentinel data before
// and after the active window, including the empty and singleton forms.
#[inline(never)]
pub fn scan(mut events: Span<u64>) -> (u128, u128) {
    let mut even = 0_u128;
    let mut odd = 0_u128;
    while !events.is_empty() {
        let value = *events.at(0);
        events = events.slice(1, events.len() - 1);
        if value % 2 == 0 {
            even += value.into();
        } else {
            odd += value.into();
        }
    };
    (even, odd)
}

#[inline(never)]
pub fn interior(mut data: Span<u64>, remove: u32) -> Span<u64> {
    for _ in 0..remove {
        data = data.slice(1, data.len() - 1);
        data = data.slice(0, data.len() - 1);
    }
    data
}

#[inline(never)]
pub fn previous(mut data: Span<u64>, remove: u32) -> Span<u64> {
    for _ in 0..remove {
        data = data.slice(0, data.len() - 1);
    }
    data
}

#[inline(never)]
pub fn recent(mut data: Span<u64>, remove: u32) -> Span<u64> {
    for _ in 0..remove {
        data = data.slice(1, data.len() - 1);
    }
    data
}

#[inline(never)]
pub fn first(data: Span<u64>) -> (u64, Span<u64>) {
    (*data.at(0), data.slice(1, data.len() - 1))
}

fn input(n: u32) -> Span<u64> {
    let mut words = array![32768, 99];
    for i in 0..n {
        words.append(i.into());
    }
    words.append(123456);
    words.span().slice(2, n)
}

fn check(view: Span<u64>, start: u32, n: u32) {
    assert!(view.len() == n);
    for i in 0..n {
        assert!(*view.at(i) == (start + i).into());
    }
}

#[test]
fn empty() {
    assert!(scan(input(0)) == (0, 0));
    assert!(interior(input(0), 0).is_empty());
}

#[test]
fn singleton() {
    assert!(first(input(1)) == (0, array![].span()));
}

#[test]
fn totals() {
    assert!(scan(input(1024)) == (261632, 262144));
}

#[test]
fn mixed() {
    check(interior(input(1024), 448), 448, 128);
}

#[test]
fn expired() {
    check(recent(input(1024), 896), 896, 128);
}

#[test]
fn historical() {
    check(previous(input(1024), 896), 0, 128);
}

#[test]
fn exhausted() {
    assert!(interior(input(256), 128).is_empty());
}

#[test]
fn checked() {
    let (x, rest) = first(input(16));
    assert!(x == 0);
    check(rest, 1, 15);
}

#[test]
#[should_panic(expected: ('u32_sub Overflow',))]
fn incomplete() {
    let _ = interior(input(255), 128);
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn first_error() {
    let _ = first(input(0));
}
