use core::num::traits::OverflowingAdd;

#[inline(never)]
fn mixed(a:u32, b:u8, c:u32, d:u16) -> u32 {
    (a + b.into()) + (c + d.into())
}
#[inline(never)]
fn weighted(a:u32, b:u8, c:u8, d:u16) -> u32 {
    a + b.into() + Into::<u8,u32>::into(c) * d.into()
}
#[inline(never)]
fn narrow(a:u32, b:u8, c:u8, d:u16) -> u32 {
    a + b.into() + c.into() + d.into()
}
#[test]
fn widenings() {
    assert!(mixed(12,9,23,5)==49);
    assert!(weighted(3,2,7,13)==96);
    assert!(narrow(1,2,3,4)==10);
    assert!(mixed(0xfffffffc,1,1,1)==0xffffffff);
}
#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn weighted_overflow() { weighted(0xffffffff,0,1,1); }
#[inline(never)]
fn escape(a:u32,b:u32,c:u32,d:u32) -> (u32,u32) {
    let partial = a+b;
    let second = c+d;
    (partial,partial+second)
}
#[inline(never)]
fn split(a:u32,b:u32,c:u32,d:u32) -> (u32,u32) {
    (a+b,c+d)
}
#[inline(never)]
fn subtract(a:u32,b:u32,c:u32) -> u32 { a - (b-c) }
#[inline(never)]
fn opposite(a:u32,b:u32,c:u32) -> u32 { a + b - c }
#[inline(never)]
fn too_wide(a:u128,b:u128,c:u128,d:u128)->u128{ (a+b)+(c+d) }
#[inline(never)]
fn choose(a:u32,b:u32,c:u32,d:u32,which:bool) -> u32 {
    let x = if which { a+b } else { a };
    x + (c+d)
}
#[test]
fn negative_controls() {
    assert!(escape(1,2,3,4)==(3,10));
    assert!(split(1,2,3,4)==(3,7));
    assert!(subtract(17,9,7)==15);
    assert!(opposite(9,8,7)==10);
    assert!(too_wide(1,2,3,4)==10);
    assert!(choose(10,3,2,1,true)==16);
    assert!(choose(10,3,2,1,false)==13);
}
#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn first_overflow() { split(0xffffffff,1,0,0); }
#[test]
#[should_panic(expected: ('u32_sub Overflow',))]
fn difference_overflow() { subtract(3,0,1); }
#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn cancellation() { opposite(0xffffffff,1,1); }
#[test]
#[should_panic(expected: ('u128_add Overflow',))]
fn width_overflow() { too_wide(0xffffffffffffffffffffffffffffffff,0,0,1); }

#[inline(never)]
fn payload(a:u8,b:u8,c:u8,d:u8)->(u8,u8) {
    let (x,overflow)=a.overflowing_add(b);
    if overflow { return (1,x); }
    let (y,overflow)=c.overflowing_add(d);
    if overflow { return (2,y); }
    let (z,overflow)=x.overflowing_add(y);
    if overflow { return (3,z); }
    (0,z)
}
#[inline(never)]
fn effects(a:u8,b:u8,c:u8,d:u8,ref log:Array<u8>)->u8 {
    let (x,overflow)=a.overflowing_add(b);
    if overflow { return 77; }
    log.append(c);
    let (y,overflow)=c.overflowing_add(d);
    if overflow { return 77; }
    let (z,overflow)=x.overflowing_add(y);
    if overflow { return 77; }
    z
}
#[test]
fn observations() {
    assert!(payload(255,3,255,4)==(1,2));
    assert!(payload(120,3,255,8)==(2,7));
    assert!(payload(120,3,150,1)==(3,18));
    assert!(payload(120,3,100,1)==(0,224));
    let mut log = array![];
    assert!(effects(255,3,1,1,ref log)==77);
    assert!(effects(120,3,255,1,ref log)==77);
    assert!(effects(120,3,150,1,ref log)==77);
    assert!(effects(120,3,100,1,ref log)==224);
    assert!(log==array![255,150,100]);
}
