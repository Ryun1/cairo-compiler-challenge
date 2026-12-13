#[inline(never)]
fn crossing(a: u256, b: u256, c: u256, d: u256, valid: bool) -> u256 {
    let p = a + b;
    assert(valid, 'invalid item');
    p + c + d
}
#[test]
#[should_panic(expected: ('u256_add Overflow',))]
fn earlier_error() {
    crossing(0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff, 1, 0, 0, false);
}
#[test]
#[should_panic(expected: ('invalid item',))]
fn observable_error() {
    crossing(0, 1, 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff, 0, false);
}
#[inline(never)]
fn escaped(a: u256,b: u256,c: u256,d: u256)->(u256,u256) {
    let x = a+b;
    (x,x+c+d)
}
#[inline(never)]
fn roots(a: u256,b: u256,c: u256,d: u256)->(u256,u256) {
    (a+b,c+d)
}
#[inline(never)]
fn difference(a: u256,b: u256,c: u256,d: u256)->u256 {
    a+b-c+d
}
#[inline(never)]
fn updated(a:u256,b:u256,c:u256,d:u256, ref log:Array<u256>)->u256 {
    let p = a+b;
    log.append(p);
    p+c+d
}
#[test]
fn negative_controls(){
    assert!(escaped(1,2,3,4)==(3,10));
    assert!(roots(1,2,3,4)==(3,7));
    assert!(difference(1,2,3,4)==4);
    let mut log = array![];
    assert!(updated(1,2,3,4,ref log)==10);
    assert!(log==array![3_u256]);
}
#[test]
#[should_panic(expected: ('u256_add Overflow',))]
fn cancellation() {
    difference(0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff,1,1,0);
}
#[inline(never)]
fn separate(a:u256,b:u256,c:u256,d:u256,e:u256,f:u256,g:u256,h:u256)->(u256,u256){
    (a+b+c+d,e+f+g+h)
}
#[test]
fn independent_roots() {
    assert!(separate(1,2,3,4,5,6,7,8)==(10,26));
}
#[test]
#[should_panic(expected: ('u256_add Overflow',))]
fn second_root() {
    separate(1,2,3,4,5,6,7,0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff);
}
