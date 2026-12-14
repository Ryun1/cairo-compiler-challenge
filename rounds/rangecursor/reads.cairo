pub fn pairs(xs: Span<i16>, ys: Span<u64>, n: u32) -> Array<(i16, u64, u32)> {
    let mut out = array![];
    for i in 0..n {
        let x = *xs.at(i);
        if x == 7 { panic_with_felt252('left'); }
        let y = *ys.at(i);
        if y == 3 { panic_with_felt252('right'); }
        out.append((x, y, i));
    }
    out
}

pub fn values(xs: Span<(u32, u64)>, n: u32) -> Array<u64> {
    let mut out = array![];
    for i in 0..n {
        let (x, y) = *xs.at(i);
        out.append(y + x.into());
    }
    out
}

pub fn section(xs: Span<u32>, a: u32, b: u32) -> Array<u32> {
    let mut out = array![];
    for i in a..b { out.append(*xs.at(i)); }
    out
}

pub fn skip(xs: Span<u32>, n: u32) -> Array<u32> {
    let mut out = array![];
    for i in 0..n {
        if i == 0 { continue; }
        out.append(*xs.at(i));
    }
    out
}

pub fn offset(xs: Span<u32>, n: u32) -> Array<u32> {
    let mut out = array![];
    for i in 0..n { out.append(*xs.at(i + 1)); }
    out
}

pub fn length(xs: Span<u32>, n: u32) -> Array<u32> {
    let mut out = array![];
    for i in 0..n { out.append(xs.len() - *xs.at(i)); }
    out
}

pub fn alias(xs: Span<u32>, n: u32) -> Array<u32> {
    let mut out = array![];
    for i in 0..n {
        out.append(*xs.at(i));
        out.append(*xs.at(0));
    }
    out
}

pub fn terminal(xs: Span<u32>, n: u32) -> Array<u32> {
    let mut out = array![];
    for i in 0..n {
        match xs.get(i) {
            Some(x) => out.append(*x.unbox()),
            None => { break; },
        }
    }
    out
}
