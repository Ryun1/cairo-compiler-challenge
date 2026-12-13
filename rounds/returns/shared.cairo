pub fn shared(a: u32, b: u32) -> (felt252, u64) {
    let n = encode(a, b);
    (n, n.try_into().unwrap())
}

#[inline(never)]
fn encode(a: u32, b: u32) -> felt252 {
    Into::<u32, felt252>::into(a) + Into::<u32, felt252>::into(b) * 4294967296
}
