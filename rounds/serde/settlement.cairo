// Normal application processing. Materialize each input and inspect its
// payload before computing the public result. Keep the remainder visible.
#[inline(never)]
pub fn settle(mut raw: Span<felt252>) -> (u128, u128, u32, u32) {
    let rows: Array<Action> = Serde::deserialize(ref raw).expect('invalid operation');
    let mut deposits = 0_u128;
    let mut charges = 0_u128;
    let mut closed = 0_u32;
    for op in rows {
        match op {
            Action::Pause => {},
            Action::Deposit(value) => { deposits += value.into(); },
            Action::Charge((principal, fee)) => {
                charges += Into::<u32, u128>::into(principal) + fee.into();
            },
            Action::Close(_) => { closed += 1; },
        }
    };
    (deposits, charges, closed, raw.len())
}

#[inline(never)]
pub fn paid(mut raw: Span<felt252>) -> (u128, u32, u32) {
    let rows: Array<Invoice> = Serde::deserialize(ref raw).expect('invalid invoice');
    let mut total = 0_u128;
    let mut code = 0_u32;
    for item in rows {
        if item.enabled { total += item.amount.into(); };
        code += item.code.into();
    };
    (total, code, raw.len())
}
