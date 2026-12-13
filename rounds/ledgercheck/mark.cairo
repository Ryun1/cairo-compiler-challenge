pub fn mark_in(b: i128, a: i64, c: i64, d: i64, e: i64, k0: u64, k1: u64, k2: u64, k3: u64, side: bool) -> (i128, i128, i128, i128) {
    let x: i128 = a.into();
    let y: i128 = c.into();
    let u: i128 = d.into();
    let v: i128 = e.into();
    let r: i128 = k0.into();
    let s: i128 = k1.into();
    let t: i128 = k2.into();
    let q: i128 = k3.into();
    let (m, n, j) = rates::spread(x, y, u, v); let p = b + r + s + t + q;
    let first = p + m;
    let second = n;
    let third = j;
    (first, second, third, 28)
}

mod rates {

    pub fn spread(x:i128, y:i128, u:i128, v:i128) -> (i128,i128,i128) {
        (x*y-u*v, x*u-y*v, x*y-u*v+u*v)
    }
}
