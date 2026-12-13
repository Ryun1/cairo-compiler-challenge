#[inline(never)]
fn accumulate(prices: Span<u128>) -> u256 {
    let mut total = 0_u256;
    for price in prices {
        let gross: u256 = (*price).into();
        total += gross / 10_000;
    };
    total
}

#[inline(never)]
fn scale(x:u128,y:u128) -> u256 {
    let a:u256 = x.into();
    let b:u256 = y.into();
    a * b / 100
}

#[inline(never)]
fn price(x:u64,y:u64) -> u256 {
    let a:u256 = x.into();
    let b:u256 = y.into();
    a * b / 100
}

#[inline(never)]
fn unbounded(x:u256) -> (u256,u256) {
    (x / 10000, x % 10000)
}

#[inline(never)]
fn rate(x:u128,y:u128) -> (u256,u256) {
    let a:u256 = x.into();
    let b:u256 = y.into();
    (a / b, a % b)
}

#[test]
#[should_panic(expected: ('Division by 0',))]
fn zero_divisor() { rate(17,0); }

#[inline(never)]
fn conditional(x:u128, big:bool) -> u256 {
    let v = if big { u256 { low:x, high:1 } } else { x.into() };
    v / 2
}
#[test]
fn mixed_join() {
    assert!(conditional(5,false) == 2);
    assert!(conditional(5,true) == 170141183460469231731687303715884105730);
}
#[inline(never)]
fn both_limbs(x:u128) -> u256 {
    u256 {low:x, high:1} % 256
}
#[test]
fn upper_nonzero() { assert!(both_limbs(511) == 255); }

#[inline(never)]
fn visible(x:u128, ref log:Array<u256>) -> u256 {
    let a:u256 = x.into();
    log.append(a);
    let q = a / 10;
    log.append(q);
    let r = a % 10;
    log.append(r);
    q
}
#[test]
fn writes() {
    let mut log = array![];
    assert!(visible(333,ref log)==33);
    assert!(log==array![333,33,3]);
}

#[inline(never)]
fn times_zero(x:u128) -> (u256,u256) {
    let a:u256 = x.into();
    (a*0,0*a)
}
#[test]
fn zero_terms() {
    assert!(times_zero(0xffffffffffffffffffffffffffffffff) == (0,0));
}
