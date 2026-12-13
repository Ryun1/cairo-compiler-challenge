#[inline(never)]
fn crossing(a: u256, b: u256, c: u256, d: u256, valid: bool) -> u256 {
    let p = a - b;
    assert(valid, 'invalid item');
    p - c - d
}
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn earlier_error() {
    crossing(0, 1, 0, 0, false);
}
#[test]
#[should_panic(expected: ('invalid item',))]
fn observable_error() {
    crossing(1, 0, 2, 0, false);
}
#[inline(never)]
fn escaped(a: u256,b: u256,c: u256,d: u256)->(u256,u256) {
    let x = a-b;
    (x,x-c-d)
}
#[inline(never)]
fn roots(a: u256,b: u256,c: u256,d: u256)->(u256,u256) {
    (a-b,c-d)
}
#[inline(never)]
fn difference(a: u256,b: u256,c: u256,d: u256)->u256 {
    a-b+c-d
}
#[inline(never)]
fn nested(a: u256,b: u256,c: u256,d: u256)->u256 {
    a-(b-c)-d
}
#[inline(never)]
fn updated(a:u256,b:u256,c:u256,d:u256, ref log:Array<u256>)->u256 {
    let p = a-b;
    log.append(p);
    p-c-d
}
#[test]
fn negative_controls(){
    assert!(escaped(10,2,3,4)==(8,1));
    assert!(roots(10,2,4,3)==(8,1));
    assert!(difference(10,2,3,4)==7);
    assert!(nested(10,4,3,2)==7);
    let mut log = array![];
    assert!(updated(10,2,3,4,ref log)==1);
    assert!(log==array![8_u256]);
}
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn cancellation() {
    difference(0,1,1,0);
}
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn invalid_rhs() {
    nested(10,1,2,1);
}
#[inline(never)]
fn separate(a:u256,b:u256,c:u256,d:u256,e:u256,f:u256,g:u256,h:u256)->(u256,u256){
    (a-b-c-d,e-f-g-h)
}
#[test]
fn independent_roots() {
    assert!(separate(10,2,3,4,50,6,7,8)==(1,29));
}
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn second_root() {
    separate(10,2,3,4,20,6,7,8);
}
#[inline(never)]
fn mixed(a:u256,b:u256,c:u256,d:u256,e:u256,f:u256,g:u256)->u256 {
    a+b+c+d-e-f-g
}
#[test]
fn mixed_success() {
    assert!(mixed(1,2,3,4,5,3,1)==1);
}
#[test]
#[should_panic(expected: ('u256_add Overflow',))]
fn mixed_first() {
    let max = 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff;
    mixed(max,1,2,3,max,max,max);
}
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn mixed_last() {
    mixed(1,2,3,4,5,3,3);
}
#[inline(never)]
fn narrow(a:u128,b:u128,c:u128,d:u128)->u256 {
    let p: u256 = a.into();
    let q: u256 = b.into();
    let r: u256 = c.into();
    let s: u256 = d.into();
    p-q-r-s
}
#[inline(never)]
fn hybrid(a:u256,b:u128,c:u128,d:u128)->u256 {
    let q: u256 = b.into();
    let r: u256 = c.into();
    let s: u256 = d.into();
    a-q-r-s
}
#[test]
fn converted_words() {
    assert!(narrow(12,3,4,5)==0);
    assert!(hybrid(13,3,4,5)==1);
}
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn converted_failure() {
    narrow(12,3,4,6);
}
mod custom {
    impl Altered of Sub<u256> {
        fn sub(lhs: u256, rhs: u256)->u256 { lhs + rhs }
    }
    #[inline(never)]
    pub fn billing(a:u256,b:u256,c:u256,d:u256)->u256 {
        let p=Altered::sub(a,b);
        let q=Altered::sub(p,c);
        Altered::sub(q,d)
    }
}
#[test]
fn custom_sub() {
    assert!(custom::billing(10,1,2,3)==16);
}
