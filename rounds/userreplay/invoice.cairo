/// Apply both caps, retain each charge and reject over-budget invoices.
pub fn bill(rows: Span<(u128, u128, u128)>, limit: u128) -> (Array<u128>, u128) {
    let mut amounts = array![];
    let mut total = 0_u128;
    for row in rows {
        let (quote, first_cap, second_cap) = *row;
        let eligible = if quote < first_cap { quote } else { first_cap };
        let amount = if eligible < second_cap { eligible } else { second_cap };
        if amount > quote || amount > first_cap || amount > second_cap {
            panic_with_felt252('uncapped');
        }
        total += amount;
        if total > limit {
            panic_with_felt252('budget');
        }
        amounts.append(amount);
    };
    (amounts, total)
}

/// Observe both a signed selection and the order of the posted values.
pub fn post(rows: Span<(i64, i64, i64)>) -> Array<(i64, i64)> {
    let mut result = array![];
    for row in rows {
        let (quote, a, b) = *row;
        let (low, high) = if a < b { (a, b) } else { (b, a) };
        let accepted = if quote < low { low } else if quote > high { high } else { quote };
        if accepted < low || accepted > high {
            panic_with_felt252('out of bounds');
        }
        result.append((quote, accepted));
    };
    result
}
