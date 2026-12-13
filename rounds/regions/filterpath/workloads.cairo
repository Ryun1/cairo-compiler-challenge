#[inline(never)]
pub fn select_indices(xs: Span<u32>, limit: u32) -> Array<u32> {
    let mut i = 0;
    let mut out = array![];
    while i < xs.len() {
        let x = *xs.at(i);
        if x < limit {
            out.append(i);
        };
        i += 1;
    };
    out
}

#[inline(never)]
pub fn select_prices(xs: Span<u64>, limit: u64) -> Array<u64> {
    let mut i = 0;
    let mut out = array![];
    while i < xs.len() {
        let x = *xs.at(i);
        if x < limit {
            out.append(x);
        };
        i += 1;
    };
    out
}

#[inline(never)]
pub fn select_rows(xs: Span<(u16, u128)>, min: u16) -> Array<u128> {
    let mut i = 0;
    let mut out = array![];
    while i < xs.len() {
        let (count, price) = *xs.at(i);
        if count >= min {
            out.append(price);
        };
        i += 1;
    };
    out
}

#[inline(never)]
pub fn match_positions(xs: Span<u32>, key: u32) -> Array<u32> {
    let mut i = 0;
    let mut out = array![];
    while i < xs.len() {
        if *xs.at(i) == key {
            out.append(i);
        };
        i += 1;
    };
    out
}

#[inline(never)]
pub fn running_check(xs: Span<u32>, limit: u32) -> felt252 {
    let mut i = 0;
    let mut state = 0;
    while i < xs.len() {
        let x = *xs.at(i);
        if x < limit {
            let index: felt252 = i.into();
            state = state * 7 + index;
        };
        i += 1;
    };
    state
}
