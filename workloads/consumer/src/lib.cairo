#[derive(Copy, Drop, Serde)]
pub struct Transfer {
    pub from: u128,
    pub to: u128,
    pub amount: u128,
}

pub fn apply_transfer(tx: Transfer) -> Option<(u128, u128)> {
    if tx.amount > tx.from {
        return None;
    }
    Some((tx.from - tx.amount, tx.to + tx.amount))
}

pub fn process(mut input: Span<felt252>) -> Array<(u128, u128)> {
    let mut result = array![];
    while !input.is_empty() {
        let tx: Transfer = Serde::deserialize(ref input).expect('invalid transfer');
        if let Some(pair) = apply_transfer(tx) {
            result.append(pair);
        }
    };
    result
}

#[cfg(test)]
mod tests {
    use super::process;

    #[test]
    fn transfer_batch() {
        let mut input = array![];
        for i in 0..64_u32 {
            input.append(i.into());
            input.append(7);
            input.append(32);
        };
        let balances = process(input.span());
        assert!(balances.len() == 32);
        for i in 0..32_u32 {
            let expected: u128 = i.into();
            assert!(*balances[i] == (expected, 39));
        };
    }

    #[test]
    #[should_panic(expected: ('invalid transfer',))]
    fn truncated_transfer() {
        process(array![100, 0].span());
    }
}
