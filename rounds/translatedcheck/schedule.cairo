/// Turn offsets into absolute intervals. Reject reversed or overlapping shifts.
pub fn roster(rows: Span<(u64, u64, u64)>) -> (Array<(u64, u64)>, u64) {
    let mut spans = array![];
    let mut previous = 0_u64;
    let mut minutes = 0_u64;
    for row in rows {
        let (base, open, close) = *row;
        if open > close { panic_with_felt252('offsets'); }
        let start = base + open;
        let end = base + close;
        if end < start { panic_with_felt252('time'); }
        if start < previous { panic_with_felt252('overlap'); }
        spans.append((start, end));
        minutes += end - start;
        previous = end;
    };
    (spans, minutes)
}
