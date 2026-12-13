#[inline(never)]
fn reverse(items:Span<u256>,start:u256)->(u256,u256){
    let mut balance=start;
    let mut spent=0_u256;
    for item in items{
        let v=*item;
        spent+=v;
        balance-=v;
    };
    (balance,spent)
}
#[test]
#[should_panic(expected: ('u256_add Overflow',))]
fn earlier_credit(){
    let max=0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff;
    reverse(array![max,1].span(),max);
}
#[inline(never)]
fn nonzero(items:Span<u256>,start:u256,opening:u256)->(u256,u256){
    let mut balance=start;
    let mut spent=opening;
    for item in items {
        let v=*item;
        balance-=v;
        spent+=v;
    };
    (balance,spent)
}
#[test]
#[should_panic(expected: ('u256_add Overflow',))]
fn unrelated_credit(){
    let max=0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff;
    nonzero(array![1].span(),1,max);
}
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn debit_first(){
    let max=0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff;
    nonzero(array![1].span(),0,max);
}
#[test]
fn alias_inputs(){
    let x=32_u256;
    assert!(nonzero(array![x,0].span(),x,x)==(0,64));
}
#[inline(never)]
fn observable(items:Span<u32>,start:u256,ref log:Array<u256>)->(u256,u256){
    let mut balance=start;
    let mut spent=0_u256;
    for item in items {
        let v:u256=(*item).into();
        balance-=v;
        log.append(spent);
        spent+=v;
    };
    (balance,spent)
}
#[test]
fn partial_state(){
    let mut log=array![];
    assert!(observable(array![5,7,4].span(),30,ref log)==(14,16));
    assert!(log==array![0_u256,5,12]);
}
#[inline(never)]
fn unequal(items:Span<u32>,start:u256)->(u256,u256){
    let mut balance=start;
    let mut spent=0_u256;
    for item in items {
        let v:u256=(*item).into();
        balance-=v;
        spent+=1;
    };
    (balance,spent)
}
#[test]
fn different_operands(){ assert!(unequal(array![5,7].span(),20)==(8,2)); }
#[inline(never)]
fn interposed(items:Span<u32>,start:u256)->(u256,u256){
    let mut balance=start;
    let mut spent=0_u256;
    for item in items {
        let v:u256=(*item).into();
        balance-=v;
        assert(balance!=0,'drained');
        spent+=v;
    };
    (balance,spent)
}
#[test]
#[should_panic(expected: ('drained',))]
fn observed_failure(){ interposed(array![5,7,1].span(),12); }
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn earlier_debit(){ interposed(array![5,7,1].span(),11); }
#[inline(never)]
fn initial_credit(items:Span<u32>,start:u256)->(u256,u256){
    let mut balance=start;
    let mut spent=8_u256;
    for item in items {
        let v:u256=(*item).into();
        balance-=v;
        spent+=v;
    };
    (balance,spent)
}
#[test]
fn starting_total(){ assert!(initial_credit(array![5,7].span(),20)==(8,20)); }
#[inline(never)]
fn two_loops(items:Span<u32>,start:u256)->(u256,u256){
    let mut balance=start;
    let mut spent=0_u256;
    for item in items {
        let v:u256=(*item).into();
        balance-=v;
        spent+=v;
    };
    for item in items {
        let v:u256=(*item).into();
        balance-=v;
        spent+=v;
    };
    (balance,spent)
}
#[test]
fn repeated(){ assert!(two_loops(array![5,7].span(),30)==(6,24)); }
