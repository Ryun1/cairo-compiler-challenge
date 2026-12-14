// The relation holds. The outer arm still contributes an observable write.
pub fn record(a: u64, b: u64, c: u64) -> Array<u64> {
    let mut events = array![a];
    let x = a - c;
    let y = b - c;
    if x == y {
        if a != b {
            panic_with_felt252('record');
        }
        events.append(x);
    }
    events.append(y);
    events
}

// Reuse the Boolean after its branch.
pub fn shared(a: u64, b: u64, c: u64) -> (bool, u64) {
    let x = a - c;
    let y = b - c;
    let conflict = a != b;
    if x == y && conflict {
        panic_with_felt252('shared');
    }
    (conflict, x)
}

// A scalar distinguishes the outer arms.
pub fn redirect(a: u64, b: u64, c: u64) -> u64 {
    let x = a - c;
    let y = b - c;
    if x == y {
        if a != b {
            panic_with_felt252('redirect');
        }
        return c;
    }
    x
}

// Neither the second difference nor its mismatch panic is redundant.
pub fn independent(a: u64, b: u64, c: u64, d: u64) -> (u64, u64) {
    let x = a - c;
    let y = b - d;
    if x == y && a != b {
        panic_with_felt252('ambiguous');
    }
    (x, y)
}

#[inline(never)]
fn note(ref events: Array<u64>, value: u64) {
    events.append(value);
    if value == 1 {
        panic_with_felt252('note');
    }
}

pub fn effect(a: u64, b: u64, c: u64) -> Array<u64> {
    let mut events = array![];
    let x = a - c;
    let y = b - c;
    if x == y {
        note(ref events, x);
        if a != b {
            panic_with_felt252('effect');
        }
    }
    events.append(y);
    events
}

#[derive(Copy, Drop)]
enum Ticket {
    Free,
    Paid: u64,
}

pub fn nominal(a: u64, b: u64, c: u64) -> u64 {
    let x = a - c;
    let y = b - c;
    let tag = if x == y {
        if a != b {
            panic_with_felt252('ticket');
        }
        Ticket::Free
    } else {
        Ticket::Paid(y)
    };
    match tag {
        Ticket::Free => 42,
        Ticket::Paid(n) => n,
    }
}

// Compare net amounts after subtracting the same fee.
pub fn net(rows: Span<(u64, u64, u64)>) -> Array<(u64, u64)> {
    let mut out = array![];
    for row in rows {
        let (a, b, fee) = *row;
        let x = a - fee;
        let y = b - fee;
        if x == y && a != b {
            panic_with_felt252('inconsistent');
        }
        out.append((x, y));
    }
    out
}
