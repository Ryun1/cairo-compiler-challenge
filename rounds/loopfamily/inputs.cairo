pub fn bill(xs: Span<u16>, ys: Span<i16>, m: u32, n: u32) -> (u64,i64) {
    let mut a = 0_u64;
    let mut i = 0;
    while i < m {
        a += (*xs.at(i)).into();
        i += 1;
    }
    let mut b = 0_i64;
    for j in 0..n {
        b -= (*ys.at(j)).into();
    }
    (a,b)
}

pub fn copy(xs: Span<u16>, first: u32, m: u32, n: u32) -> Array<u16> {
    let mut out = array![];
    for i in first..m { out.append(*xs.at(i)); }
    for j in 0..n {
        let x = *xs.at(j);
        if x == 4 { break; }
        out.append(x);
    }
    out
}

pub fn append(xs: Span<u16>, m: u32, n: u32) -> u64 {
    let mut total = 0_u64;
    for i in 0..m {
        let x = *xs.at(i);
        if x == 4 { panic_with_felt252('first'); }
        total += x.into();
    }
    for j in 0..n {
        let x = *xs.at(j);
        if x == 5 { panic_with_felt252('second'); }
        total += x.into();
    }
    total
}

pub fn nested(xs: Span<u16>, n: u32) -> u64 {
    let mut total = 0_u64;
    for i in 0..n {
        for j in 0..i { total += (*xs.at(j)).into(); }
    }
    total
}

pub fn debit(xs: Span<u16>, m: u32, n: u32, mut balance: u64) -> u64 {
    let mut i = 0;
    while i < m { balance -= (*xs.at(i)).into(); i += 1; }
    let mut j = 0;
    while j < n { balance -= (*xs.at(j)).into(); j += 1; }
    balance
}

pub fn serial(xs: Span<u16>, m: u32, n: u32) -> Array<u16> {
    let mut out = array![];
    let mut i = 0;
    while i < m { out.append(*xs.at(i)); i += 1; }
    while i < n { out.append(*xs.at(i)); i += 1; }
    out
}
