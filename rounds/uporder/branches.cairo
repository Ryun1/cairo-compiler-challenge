pub fn debit(x:u128,y:u128)->u128{
    if y>x {return 42;} x-y
}
pub fn sorted(a:u64,b:u64,c:u64)->u64{
    if b<a {return 0;} if c<b {return 1;} if c<a {return 2;} c-b
}
pub fn refund(a:u128,b:u128)->u128{
    let s=a+b;
    if s<a {return 42;} s
}
pub fn guard(a:u128,b:u128)->u128{
    if a<b {return 1;} if b>a {return 2;} a
}
pub fn round(a:u128,b:u128)->u128{
    if a<b {return 1;} if b<a {return 2;} if a==b {return 3;} 4
}
