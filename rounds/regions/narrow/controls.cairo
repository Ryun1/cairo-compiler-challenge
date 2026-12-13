#[inline(never)]
fn prepared(a:u256,b:u64,c:u32,d:u8)->u256 {
    let x:u256=b.into();
    let y:u256=c.into();
    let z:u256=d.into();
    a-x-y-z
}
#[inline(never)]
fn parts(a:u256,b:u128,c:u128,d:u128)->u256 {
    a-u256{low:b, high:0}-u256{low:c, high:0}-u256{low:d, high:0}
}
#[inline(never)]
fn escaping(a:u256,b:u64,c:u64)->(u256,u256){
    let p=a-b.into();
    (p,p-c.into())
}
#[inline(never)]
fn separate(a:u256,b:u64,c:u32,d:u8,e:u256)->(u256,u256){
    (a-b.into()-c.into()-d.into(),e-d.into()-b.into())
}
#[inline(never)]
fn bridge(a:u256,b:u64,c:u32,d:u8,e:u256,f:u256,g:u256)->u256{
    a+e+f+g-b.into()-c.into()-d.into()
}
#[inline(never)]
fn refill(a:u256,b:u64,c:u64,d:u64,e:u64)->u256 {
    a-b.into()+c.into()-d.into()-e.into()
}
#[inline(never)]
fn observe(a:u256,b:u64,c:u64,d:u64,ref log:Array<u256>)->u256 {
    let p=a-b.into();
    log.append(p);
    p-c.into()-d.into()
}
#[inline(never)]
fn checked(a:u256,b:u64,c:u64,d:u64,valid:bool)->u256 {
    let p=a-b.into();
    assert(valid,'bad input');
    p-c.into()-d.into()
}
#[test]
fn existing_words() {
    assert!(prepared(10,1,2,3)==4);
    assert!(parts(10,1,2,3)==4);
}
#[test]
fn escaped(){ assert!(escaping(10,1,2)==(9,7)); }
#[test]
fn independent(){
    assert!(separate(10,1,2,3,20)==(4,16));
    assert!(bridge(10,1,2,3,4,5,6)==19);
}
#[test]
#[should_panic(expected: ('u256_add Overflow',))]
fn priority(){
    bridge(0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff,1,2,3,1,2,3);
}
#[test]
fn observed(){
    let mut log = array![];
    assert!(observe(10,1,2,3,ref log)==4);
    assert!(log==array![9_u256]);
}
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn fail_first(){ checked(1,2,3,4,false); }
#[test]
#[should_panic(expected: ('bad input',))]
fn fail_later(){ checked(2,1,3,4,false); }
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn cancelled(){ refill(0,1,2,1,0); }
#[inline(never)]
fn amount(x:u64)->u256 {
    assert(x<100,'not allowed');
    x.into()
}
#[inline(never)]
fn altered(a:u256,b:u64,c:u64,d:u64)->u256 {
    a-b.into()-amount(c)-d.into()
}
#[test]
#[should_panic(expected: ('not allowed',))]
fn custom_failure(){ altered(10,1,100,1); }
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn custom_debit_failure(){ altered(0,1,100,1); }
#[inline(never)]
fn plain(x:u64)->u256 { x.into() + 10 }
#[inline(never)]
fn user_call(a:u256,b:u64,c:u64,d:u64)->u256 {
    a-plain(b)-plain(c)-plain(d)
}
#[test]
fn preserve_user_code(){ assert!(user_call(100,1,2,3)==64); }
#[inline(never)]
fn repeated(a:u256,x:u64)->u256 {
    a-x.into()-x.into()-x.into()
}
#[test]
fn same_amount(){ assert!(repeated(100,10)==70); }
#[inline(never)]
fn literal(a:u256)->u256 {
    a-3_u64.into()-4_u64.into()-5_u64.into()
}
#[test]
fn static_scalars(){ assert!(literal(100)==88); }
#[inline(never)]
fn narrow(a:u64,b:u64,c:u64,d:u64)->u256 {
    let p:u256=a.into();
    p-b.into()-c.into()-d.into()
}
#[test]
fn no_high(){ assert!(narrow(100,10,5,4)==81); }
#[inline(never)]
fn high_debits(a:u256,x:u128,y:u128,z:u128)->u256 {
    let p: u256=x.into();
    let q: u256=y.into();
    let r: u256=z.into();
    a-p-q-r
}
#[test]
fn full_carry(){
    let max=0xffffffffffffffffffffffffffffffff;
    assert!(high_debits(u256{low:0,high:3},max,max,max)==3);
}
