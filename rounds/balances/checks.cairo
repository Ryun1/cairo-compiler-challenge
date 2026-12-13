#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn debit_high_overflow() { move_balances(7,1,W); }
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn debit_borrow_overflow() { move_balances(W,W,W+1); }
#[test]
#[should_panic(expected: ('u256_add Overflow',))]
fn credit_high_overflow() { move_balances(W,0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff,W); }
#[test]
#[should_panic(expected: ('u256_add Overflow',))]
fn credit_carry_overflow() { move_balances(7,0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff,1); }
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn debit_before_credit() { move_balances(0,0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff,1); }

#[inline(never)]
fn visible_overflow(x:u256,y:u256) -> (u256,bool) {
    core::num::traits::OverflowingAdd::overflowing_add(x,y)
}
#[test]
fn observed_tag() {
    assert!(visible_overflow(1,0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff)==(0,true));
    assert!(visible_overflow(1,W-1)==(W,false));
    assert!(visible_overflow(W,0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff)==(W-1,true));
}

#[inline(never)]
fn checked_effect(x:u128,y:u128,a:u128,b:u128,ref log:Array<u128>) -> Option<u128> {
    let (high,bad) = core::num::traits::OverflowingAdd::overflowing_add(x,y);
    log.append(high);
    let (low,carry) = core::num::traits::OverflowingAdd::overflowing_add(a,b);
    if carry {return None;}
    if bad {return None;}
    Some(low)
}
#[test]
fn effect_precedes_failure() {
    let mut log = array![];
    assert!(checked_effect(0xffffffffffffffffffffffffffffffff,2,4,5,ref log)==None);
    assert!(checked_effect(3,4,0xffffffffffffffffffffffffffffffff,1,ref log)==None);
    assert!(checked_effect(5,6,7,8,ref log)==Some(15));
    assert!(log==array![1,7,11]);
}
