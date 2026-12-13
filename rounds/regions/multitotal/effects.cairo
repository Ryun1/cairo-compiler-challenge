#[inline(never)]
fn partially_checked(xs: Span<i32>, ys: Span<i32>, mut reserve: i64, stop: u32) -> (i64,i64,i64) {
    let mut i = 0;
    let mut left = 0_i64;
    let mut right = 0_i64;
    while i < xs.len() {
        let x: i64 = (*xs.at(i)).into();
        left += x;
        reserve += x;
        assert(i != stop, 'audit');
        right += (*ys.at(i)).into();
        i += 1;
    };
    (left, reserve, right)
}
#[test]
fn all_fit() {
    let xs = array![3,-5,1,2,6,11,-7,2];
    assert!(partially_checked(xs.span(),xs.span(),-18,8) == (13,-5,13));
}
#[test]
#[should_panic(expected: ('i64_add Overflow',))]
fn first_failure() {
    partially_checked(array![0,0,0,1].span(),array![5,6,7].span(),9223372036854775807,3);
}
#[test]
#[should_panic(expected: ('i64_add Underflow',))]
fn first_underflow() {
    partially_checked(array![0,0,0,-1].span(),array![5,6,7].span(),-9223372036854775808,3);
}
#[test]
#[should_panic(expected: ('audit',))]
fn middle_failure() {
    partially_checked(array![0,0,0,1].span(),array![5,6,7].span(),9223372036854775806,3);
}
#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn missing_failure() {
    partially_checked(array![0,0,0,1].span(),array![5,6,7].span(),9223372036854775806,4);
}

#[inline(never)]
fn observed(rows: Span<(i16,i16)>, ref log: Array<i64>) -> (i64,i64,i64) {
    let mut i = 0;
    let mut net = 0_i64;
    let mut visible = 0_i64;
    let mut reverse = 0_i64;
    while i < rows.len() {
        let (a,b) = *rows.at(i);
        net += a.into();
        visible += b.into();
        log.append(visible);
        reverse -= b.into();
        i += 1;
    };
    (net,visible,reverse)
}
#[test]
fn prefix_order() {
    let rows = array![(1,-8), (1,4), (1,6), (1,-2), (1,3), (1,-7), (1,9), (1,-4)];
    let mut log = array![];
    assert!(observed(rows.span(),ref log) == (8,1,-1));
    assert!(log == array![-8_i64,-4,2,0,3,-4,5,1]);
}

#[inline(never)]
fn dependent(xs: Span<i32>) -> (i64,i64,i64) {
    let mut i = 0;
    let mut prefix = 0_i64;
    let mut second = 0_i64;
    let mut third = 0_i64;
    while i < xs.len() {
        let x:i64 = (*xs.at(i)).into();
        prefix += x;
        second += prefix;
        third += x;
        i += 1;
    };
    (prefix,second,third)
}
#[test]
fn prefix_dependency() {
    assert!(dependent(array![1,2,3,4,5,6,7,8].span())==(36,120,36));
}

#[inline(never)]
fn stopped(mut i:u32, first:i32, second:u16, stop:u32, code:u32)->(i64,u64) {
    let mut left = 0_i64;
    let mut right = 0_u64;
    while i!=stop {
        left += first.into();
        assert(i!=code, 'audit');
        right += second.into();
        i+=1;
    };
    (left,right)
}
#[test]
fn last_valid() { assert!(stopped(0xfffffffa,-7,9,0xffffffff,0)==(-35,45)); }
#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn last_fails() { stopped(0xfffffffa,-7,9,0,1); }
#[test]
#[should_panic(expected: ('audit',))]
fn audit_first() { stopped(0xfffffffa,-7,9,0,0xffffffff); }

#[inline(never)]
fn unbounded(xs:Span<(i32,i64,i64)>) -> (i64,i128,i64) {
    let mut i = 0;
    let mut total = 0_i64;
    let mut full = 0_i128;
    let mut count = 0_i64;
    while i < xs.len() {
        let (x,y,z) = *xs.at(i);
        let a: i128 = y.into();
        let b: i128 = z.into();
        total += x.into();
        full += a*b;
        count += x.into();
        i += 1;
    };
    (total,full,count)
}
#[test]
#[should_panic(expected: ('i128_add Overflow',))]
fn unbounded_overflow() {
    let lo = -9223372036854775808_i64;
    unbounded(array![(1,0,1),(-2,0,1),(3,lo,lo),(4,lo,lo),(5,lo,1)].span());
}
#[test]
#[should_panic(expected: ('i128_add Underflow',))]
fn unbounded_underflow() {
    let lo = -9223372036854775808_i64;
    let hi = 9223372036854775807_i64;
    unbounded(array![(1,0,1),(-2,0,1),(3,lo,hi),(4,lo,hi),(5,lo,hi)].span());
}
#[test]
fn unbounded_success() {
    assert!(unbounded(array![(1,5,1),(-2,0,1),(3,4,-3),(4,-1,-1),(5,3,2)].span())==(11,0,11));
}

#[inline(never)]
fn skipped(xs:Span<(i16,i16)>,mut n:u32) -> (i64,i64) {
    let mut i = 0;
    let mut a = 0_i64;
    let mut b = 0_i64;
    while i < xs.len() {
        let (x,y) = *xs.at(i);
        a += x.into();
        b -= y.into();
        if n>0 { n-=1; continue; };
        i += 1;
    };
    (a,b)
}
#[test]
fn repeated() { assert!(skipped(array![(3,-4),(-2,0)].span(),3) == (10,16)); }
