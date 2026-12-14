#[inline(never)]
pub fn settle(entries: Span<(i32,i32,i32)>) -> i128 {
    let mut i = 0;
    let mut total = 0_i128;
    while i < entries.len() {
        let (gross, tax, extra) = *entries.at(i);
        total += gross.into();
        total -= tax.into();
        total += extra.into();
        i += 1;
    };
    total
}

#[inline(never)]
pub fn loads(entries: Span<(u16,u16,u16)>) -> u64 {
    let mut i = 0;
    let mut total = 0_u64;
    while i < entries.len() {
        let (net, freight, duty) = *entries.at(i);
        total += net.into();
        total += freight.into();
        total += duty.into();
        i += 1;
    };
    total
}

#[inline(never)]
pub fn frame(xs: Span<i16>, ys: Span<i16>) -> i64 {
    let mut i = 0;
    let mut total = 0_i64;
    while i < xs.len() {
        total += (*xs.at(i)).into();
        total -= (*ys.at(i)).into();
        i += 1;
    };
    total
}
