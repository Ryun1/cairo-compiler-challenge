pub fn event(start:u64,a:u64,b:u64)->(u64,u64){
    if a>b {return (0,0);}
    let x=start+a;
    let y=start+b;
    if x>y {panic_with_felt252('overlap');}
    (x,y)
}
pub fn rebated(base:i64,a:i64,b:i64)->(i64,i64){
    if a<b {return (0,0);}
    let x=base-a;
    let y=base-b;
    if x>y {panic_with_felt252('price');}
    (x,y)
}
pub fn cancel(base:u128,a:u128,b:u128)->u128{
    let x=base+a;
    let y=base+b;
    if x>=y {return 0;}
    if b<=a {panic_with_felt252('bad');}
    x
}
