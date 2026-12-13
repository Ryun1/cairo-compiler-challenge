#[inline(never)]
pub fn positions(entries: Span<(u32,u32)>) -> (u64,u64) {
    let mut i = 0;
    let mut filled = 0_u64;
    let mut cancelled = 0_u64;
    while i < entries.len() {
        let (a,b) = *entries.at(i);
        filled += a.into();
        cancelled += b.into();
        i += 1;
    };
    (filled, cancelled)
}

#[inline(never)]
pub fn movements(entries: Span<(i32,i32)>) -> (i64,i64) {
    let mut i = 0;
    let mut lower = 0_i64;
    let mut upper = 0_i64;
    while i < entries.len() {
        let (a,b) = *entries.at(i);
        lower += a.into();
        upper += b.into();
        i += 1;
    };
    (lower, upper)
}

#[inline(never)]
pub fn moments(samples: Span<i32>) -> (i64,i128) {
    let mut i = 0;
    let mut first = 0_i64;
    let mut second = 0_i128;
    while i < samples.len() {
        let x = *samples.at(i);
        let n: i128 = x.into();
        first += x.into();
        second += n*n;
        i += 1;
    };
    (first, second)
}

#[inline(never)]
pub fn covariance(samples: Span<(i32,i32)>) -> (i64,i64,i128,i128,i128) {
    let mut i = 0;
    let mut sum_x = 0_i64;
    let mut sum_y = 0_i64;
    let mut xx = 0_i128;
    let mut yy = 0_i128;
    let mut xy = 0_i128;
    while i < samples.len() {
        let (x,y) = *samples.at(i);
        let a: i128 = x.into();
        let b: i128 = y.into();
        sum_x += x.into();
        sum_y += y.into();
        xx += a*a;
        yy += b*b;
        xy += a*b;
        i += 1;
    };
    (sum_x, sum_y, xx, yy, xy)
}

#[inline(never)]
pub fn revenue(lines: Span<(u32,u32)>) -> (u64,u128) {
    let mut i = 0;
    let mut units = 0_u64;
    let mut amount = 0_u128;
    while i < lines.len() {
        let (quantity,price) = *lines.at(i);
        let n:u128 = quantity.into();
        let p:u128 = price.into();
        units += quantity.into();
        amount += n*p;
        i += 1;
    };
    (units,amount)
}

#[inline(never)]
pub fn inventory(lines: Span<(u32,i32)>) -> (u64,i64,i128) {
    let mut i = 0;
    let mut units = 0_u64;
    let mut change = 0_i64;
    let mut net = 0_i128;
    while i < lines.len() {
        let (quantity,delta) = *lines.at(i);
        let n:i128 = quantity.into();
        let p:i128 = delta.into();
        units += quantity.into();
        change += delta.into();
        net -= n*p;
        i += 1;
    };
    (units,change,net)
}

#[inline(never)]
pub fn risk(xs: Span<i32>, ys: Span<i32>) -> (i64,i64,i128) {
    let mut i = 0;
    let mut sum_x = 0_i64;
    let mut sum_y = 0_i64;
    let mut xy = 0_i128;
    while i < xs.len() {
        let x = *xs.at(i);
        sum_x += x.into();
        let y = *ys.at(i);
        sum_y += y.into();
        let a: i128 = x.into();
        let b: i128 = y.into();
        xy += a*b;
        i += 1;
    };
    (sum_x,sum_y,xy)
}
