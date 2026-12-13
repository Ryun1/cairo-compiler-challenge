#[inline(never)]
fn invoice(orders: Span<(u64, u64)>) -> u256 {
    let mut total = 0_u256;
    for item in orders {
        let (quantity, unit_price) = *item;
        let q:u256 = quantity.into();
        let p:u256 = unit_price.into();
        total += q*p / 10000;
    };
    total
}

#[inline(never)]
fn pro_rata(x:u64, y:u32, shares:u128) -> u256 {
    let a:u256 = x.into();
    let b:u256 = y.into();
    let c:u256 = shares.into();
    a*b / c
}

#[test]
#[should_panic(expected: ('Division by 0',))]
fn no_shares() { pro_rata(10,11,0); }

#[inline(never)]
fn sale(x:u64, y:u64, ref writes:Array<u256>) {
    let a:u256 = x.into();
    let b:u256 = y.into();
    writes.append(a);
    let amount = a*b;
    writes.append(amount);
    writes.append(amount/100);
    writes.append(amount%100);
}

#[test]
fn preserve_order() {
    let mut writes = array![];
    sale(171,237,ref writes);
    assert!(writes==array![171,40527,405,27]);
}

#[inline(never)]
fn high_denominator(x:u64, y:u64) -> u256 {
    let a:u256 = x.into();
    let b:u256 = y.into();
    a*b % 340282366920938463463374607431768211456
}

#[inline(never)]
fn high_product(x:u64, y:u128) -> u256 {
    let a:u256 = x.into();
    let b:u256 = y.into();
    a*b / 100
}

#[inline(never)]
fn high_price(x:u64, y:u64) -> u256 {
    let a = u256 { low:x.into(), high:1 };
    let b:u256 = y.into();
    a*b / 100
}

#[inline(never)]
fn high_both(x:u64,y:u64) -> u256 {
    let a = u256 { low:x.into(), high:1 };
    let b = u256 { low:y.into(), high:1 };
    a*b
}

#[test]
#[should_panic(expected: ('u256_mul Overflow',))]
fn preserve_overflow() { high_both(1,1); }

#[inline(never)]
fn raw_product(x:u64, y:u64) -> u256 {
    let a:u256 = x.into();
    let b:u256 = y.into();
    a*b
}

#[inline(never)]
fn separate_limbs(x:u64, y:u64) -> (u128,u128) {
    let a:u256 = x.into();
    let b:u256 = y.into();
    let p = a*b;
    (p.low,p.high)
}
