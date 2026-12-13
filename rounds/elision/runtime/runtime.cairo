#[inline(never)]
fn distribute(prices: Span<(u128, u128)>) -> u256 {
    let mut total = 0_u256;
    for item in prices {
        let (x, y) = *item;
        let amount:u256 = x.into();
        let divisor:u256 = y.into();
        total += amount / divisor;
    };
    total
}

#[inline(never)]
fn runtime_chain(x:u128, y:u128, z:u128) -> u256 {
    let a:u256 = x.into();
    let b:u256 = y.into();
    let c:u256 = z.into();
    (a / b) % c
}

#[inline(never)]
fn visible_steps(x:u128, y:u128, ref log:Array<u256>) {
    let a:u256 = x.into();
    let b:u256 = y.into();
    log.append(b);
    let q = a / b;
    log.append(q);
    let r = a % b;
    log.append(r);
}
#[test]
fn runtime_effects() {
    let mut log = array![];
    visible_steps(333,10,ref log);
    assert!(log==array![10,33,3]);
}

#[inline(never)]
fn mixed_high(x:u128, y:u128, large:bool) -> (u256,u256) {
    let a:u256=x.into();
    let b = if large { u256 {low:y,high:1} } else { y.into() };
    (a / b, a % b)
}
#[test]
fn mixed_high_guard() {
    assert!(mixed_high(25,3,false)==(8,1));
    assert!(mixed_high(25,3,true)==(0,25));
    assert!(mixed_high(25,0,true)==(0,25));
}

#[inline(never)]
fn high_input(x:u128, y:u128) -> (u256,u256) {
    let a=u256{low:x,high:1};
    let b:u256=y.into();
    (a / b, a % b)
}

#[inline(never)]
fn shared(x:u128, y:u128) -> (u256, u256, NonZero<u256>) {
    let a:u256=x.into();
    let b:u256=y.into();
    let d:NonZero<u256> = b.try_into().unwrap();
    let (q,r) = core::num::traits::DivRem::div_rem(a,d);
    (q,r,d)
}
#[test]
fn shared_witness() {
    let (q,r,d) = shared(327, 12);
    assert!(q==27 && r==3 && d.into()==12_u256);
}

#[inline(never)]
fn fallible(x:u128, y:u128) -> Option<(u256,u256)> {
    let a:u256=x.into();
    let b:u256=y.into();
    let d:NonZero<u256> = b.try_into()?;
    Some(core::num::traits::DivRem::div_rem(a,d))
}
#[test]
fn fallible_zero() {
    assert!(fallible(21,0)==None);
    assert!(fallible(0,1)==Some((0,0)));
    assert!(fallible(31,5)==Some((6,1)));
}

#[test]
#[should_panic(expected: ('Division by 0',))]
fn first_denominator_zero() { runtime_chain(17,0,3); }
#[test]
#[should_panic(expected: ('Division by 0',))]
fn second_denominator_zero() { runtime_chain(17,3,0); }
#[test]
#[should_panic(expected: ('Division by 0',))]
fn late_zero() { distribute(array![(15,2),(0,3),(9,0),(3,2)].span()); }
