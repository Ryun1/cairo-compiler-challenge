pub fn pay(a:u64,b:u64)->u64{
    let paid=if a<b {a} else {b};
    if paid>a {panic_with_felt252('limit');}
    if paid>b {panic_with_felt252('cap');}
    paid
}
pub fn pair(a:i64,b:i64)->bool{
    let (x,y)=if a<b {(a,b)} else {(b,a)};
    x<=y
}
pub fn tri(a:u64,b:u64,c:u64)->bool{
    let first=if a<b {a} else {b};
    let second=if first<c {first} else {c};
    second<=a && second<=b && second<=c
}
