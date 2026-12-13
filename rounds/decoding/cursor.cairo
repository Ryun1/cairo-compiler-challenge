#[derive(Copy, Drop, Serde)]
struct Quote {
    code: u16,
    amount: u64,
    enabled: bool,
}

#[inline(never)]
pub fn decode(mut data: Span<felt252>) -> u64 {
    if data.is_empty() {
        return 0;
    }
    let q: Quote = Serde::deserialize(ref data).expect('invalid quote');
    if q.enabled { q.amount } else { 0 }
}

// On failure the cursor still points past every consumed field.
#[inline(never)]
pub fn consumed(mut data: Span<felt252>) -> (bool, u32) {
    if data.is_empty() {
        return (false, 0);
    }
    let q: Option<Quote> = Serde::deserialize(ref data);
    match q {
        Some(_) => (true, data.len()),
        None => (false, data.len()),
    }
}

#[inline(never)]
pub fn separate(guard: Span<felt252>, mut data: Span<felt252>) -> u64 {
    if guard.is_empty() {
        return 777;
    }
    let q: Quote = Serde::deserialize(ref data).expect('wrong input');
    q.amount
}

#[inline(never)]
fn retained(ref data: Span<felt252>) -> Option<Quote> {
    Serde::deserialize(ref data)
}

#[inline(never)]
pub fn pinned(mut data: Span<felt252>) -> u64 {
    if data.is_empty() {
        return 0;
    }
    let q = retained(ref data).expect('invalid quote');
    q.amount
}

#[inline(never)]
pub fn after_move(mut data: Span<felt252>) -> u64 {
    if data.is_empty() {
        return 0;
    }
    let _ = data.pop_front();
    let q: Quote = Serde::deserialize(ref data).expect('missing quote');
    q.amount
}
