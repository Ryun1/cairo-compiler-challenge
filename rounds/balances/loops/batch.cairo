pub fn batch_transfer(items: Span<u32>, initial: u256) -> (u256, u256) {
    let mut balance = initial;
    let mut spent = 0_u256;
    for amount in items {
        let v: u256 = (*amount).into();
        balance -= v;
        spent += v;
    };
    (balance,spent)
}
