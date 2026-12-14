// Stream processing with explicit end-of-input guards.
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
pub fn latest(mut events: Span<u64>, max_id: u64) -> Option<u64> {
    while !events.is_empty() {
        let id = *events.pop_back().expect('empty event stream');
        if id <= max_id {
            return Some(id);
        }
    };
    None
}

#[inline(never)]
pub fn locate(mut events: Span<u64>, id: u64) -> Span<u64> {
    while !events.is_empty() {
        if *events.pop_front().unwrap() == id {
            break;
        }
    };
    events
}

#[inline(never)]
pub fn first(events: Span<u64>) -> Option<u64> {
    if events.is_empty() { return None; }
    Some(*events.at(0))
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
    assert!(first(input(0)).is_none());
}

#[test]
fn singleton() {
    assert!(first(input(1)) == Some(0));
}

#[test]
fn totals() {
    assert!(scan(input(1024)) == (261632, 262144));
}

#[test]
fn historical() {
    assert!(latest(input(1024), 12) == Some(12));
}

#[test]
fn recent() {
    assert!(latest(input(1024), 1023) == Some(1023));
}

#[test]
fn absent() {
    assert!(latest(input(1024).slice(1, 1023), 0).is_none());
}

#[test]
fn previous() {
    check(locate(input(1024), 895), 896, 128);
}

#[test]
fn unknown() {
    assert!(locate(input(1024), 1024).is_empty());
}
